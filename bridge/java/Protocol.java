package spdai;

import org.json.JSONException;
import org.json.JSONObject;
import org.json.JSONTokener;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import java.util.function.Function;

/** Requests contain nested objects, ASCII identifiers, integer versions and signed cell pairs. */
final class Protocol {
    private static final int MAX_LINE = 1024 * 1024;
    private static final Set<String> OPS = Set.of("reset_game", "get_observation",
            "perform_action", "get_game_status");

    private static String validate(JSONObject request) {
        if (!Integer.valueOf(1).equals(request.opt("v"))) return "unsupported_version";
        if (!(request.opt("id") instanceof String id) || !id.matches("[A-Za-z0-9_-]{1,80}")
                || request.optJSONObject("args") == null) return "bad_request";
        String op = request.optString("op");
        if (!OPS.contains(op)) return "bad_request";
        Set<String> required = switch (op) {
            case "reset_game" -> Set.of("v", "id", "op", "args");
            case "perform_action" -> Set.of("v", "id", "op", "args", "episode", "revision");
            default -> Set.of("v", "id", "op", "args", "episode");
        };
        return required.equals(request.keySet()) ? null : "bad_request";
    }

    private static JSONObject error(Object id, String code) {
        return new JSONObject().put("v", 1).put("id", id == null ? JSONObject.NULL : id)
                .put("ok", false).put("episode", JSONObject.NULL).put("revision", JSONObject.NULL)
                .put("error", new JSONObject().put("code", code).put("consumed", false));
    }

    private static JSONObject parse(byte[] bytes) throws CharacterCodingException {
        String text = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
        // Bound nesting before calling the release's permissive org.json parser.
        String number = "-?(?:0|[1-9][0-9]*+)";
        String syntax = text.replaceAll("\\[\\s*" + number + "\\s*,\\s*" + number + "\\s*\\]", "0")
                .replaceAll("\"[A-Za-z0-9_ -]*+\"", "0");
        int depth = 0;
        for (char c : syntax.toCharArray()) {
            if (c == '{') depth++;
            if (c == '}') depth--;
            if (depth > 4 || depth < 0 || "{}:,0123456789 \t\r".indexOf(c) == -1) {
                throw new JSONException("invalid token");
            }
        }
        JSONTokener tokens = new JSONTokener(text);
        JSONObject request = new JSONObject(tokens);
        if (tokens.nextClean() != 0 || syntax.matches("(?s).*,\\s*\\}.*")) throw new JSONException("invalid end");
        return request;
    }

    static void serve(InputStream input, PrintStream output, Function<JSONObject, JSONObject> submit) {
        var seen = new HashSet<String>();
        JSONObject previous = null;
        JSONObject reply = null;
        var stream = new BufferedInputStream(input);
        var line = new ByteArrayOutputStream();
        try {
            for (int b; (b = stream.read()) != -1;) {
                if (b != '\n') {
                    if (line.size() >= MAX_LINE) return;
                    line.write(b);
                    continue;
                }
                JSONObject result;
                try {
                    JSONObject request = parse(line.toByteArray());
                    String code = validate(request);
                    if (code != null) result = error(request.opt("id"), code);
                    else if (request.similar(previous)) result = reply;
                    else if (!seen.add(request.getString("id"))) result = error(request.get("id"), "duplicate_id");
                    else {
                        previous = request;
                        reply = submit.apply(request);
                        result = reply;
                    }
                } catch (JSONException | CharacterCodingException malformed) {
                    result = error(null, "bad_request");
                }
                line.reset();
                output.write((result + "\n").getBytes(StandardCharsets.UTF_8));
                output.flush();
                if (output.checkError()) return;
            }
        } catch (IOException disconnected) {
            // The owner has closed the pipe. The render loop exits on the next frame.
        }
    }
}
