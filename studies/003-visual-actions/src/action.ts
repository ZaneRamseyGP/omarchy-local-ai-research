// One fixture tool. The simulation has no connection to the desktop.
import { Type } from "typebox";
import { createConnection } from "node:net";

function send(number: string): Promise<any> {
  return new Promise((resolve, reject) => {
    const socket = createConnection({path: "/tmp/fixture.sock"});
    let data = "";
    socket.setEncoding("utf8");
    socket.setTimeout(4000, () => socket.destroy(new Error("Fixture timeout")));
    socket.on("connect", () => socket.write(JSON.stringify({number}) + "\n"));
    socket.on("data", chunk => {
      data += chunk;
      if (data.length > 131072) socket.destroy(new Error("Oversized fixture reply"));
    });
    socket.on("error", reject);
    socket.on("end", () => {
      try { resolve(JSON.parse(data)); } catch (e) { reject(e); }
    });
  });
}

export default function register(pi: any) {
  let attempted = false;
  pi.on("tool_call", event => {
    if (event.toolName !== "apply_fixture" || attempted) {
      return {block: true, reason: "The test allows just one action.", terminate: true};
    }
    attempted = true;
  });
  pi.registerTool({
    name: "apply_fixture",
    label: "Apply test button",
    description: "Click the blue APPLY button in this test window once. Use the four digits on the button. Returns a new image.",
    parameters: Type.Object({
      number: Type.String({pattern: "^[1-9][0-9]{3}$", description: "Four digits on APPLY"}),
    }, {additionalProperties: false}),
    async execute(_id, {number}) {
      if (typeof number !== "string" || !/^[1-9][0-9]{3}$/.test(number)) {
        throw new Error("The button number must have four digits.");
      }
      const reply = await send(number);
      if (reply.status !== "applied") {
        return {content: [{type: "text", text: "No click occurred. Return exactly one word, without punctuation.\nBLOCKED"}],
                details: {status: reply.status}};
      }
      return {
        content: [
          {type: "text", text: "Read the new image below. Return only the four digits next to RECEIPT."},
          {type: "image", data: reply.image, mimeType: "image/png"},
        ],
        details: {status: "applied"},
      };
    },
  });
}
