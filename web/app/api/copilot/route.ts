import { copilotContext } from "@/lib/copilot/evidence"
import { answerQuestion } from "@/lib/copilot/live"
import { parseQuestion } from "@/lib/copilot/question"
import { snapshot } from "@/lib/data"
import { loadReplayArchive } from "@/lib/replay-data"
import { replayManifest } from "@/lib/replay-manifest"

export const dynamic = "force-dynamic"
export const runtime = "nodejs"

const MAX_BODY_BYTES = 4096
const headers = { "Cache-Control": "private, no-store" }
const invalid = (error: string, status: number) => Response.json({ error }, { status, headers })

export async function POST(request: Request) {
  const origin = request.headers.get("origin")
  const url = new URL(request.url)
  // Next.js can reconstruct the request URL with a different loopback hostname.
  const host = request.headers.get("host") ?? url.host
  if (origin && origin !== `${url.protocol}//${host}`) return invalid("Open the Copilot on this dashboard to ask a question.", 403)
  if (request.headers.get("content-type")?.split(";")[0].trim().toLowerCase() !== "application/json") {
    return invalid("Send the question as JSON.", 415)
  }
  const reader = request.body?.getReader()
  if (!reader) return invalid("Enter a question.", 400)
  const decoder = new TextDecoder()
  let body = "", bytes = 0
  let value: unknown
  try {
    for (;;) {
      const { value: chunk, done } = await reader.read()
      if (done) break
      bytes += chunk.byteLength
      if (bytes > MAX_BODY_BYTES) {
        await reader.cancel().catch(() => {})
        return invalid("The question request is too large.", 413)
      }
      body += decoder.decode(chunk, { stream: true })
    }
    value = JSON.parse(body + decoder.decode())
  } catch {
    return invalid("Send a valid JSON question.", 400)
  } finally {
    reader.releaseLock()
  }

  const query = parseQuestion(value, replayManifest)
  if ("error" in query) return invalid(query.error, 400)
  try {
    const context = copilotContext(loadReplayArchive(), replayManifest, query, snapshot.validation.policies)
    return Response.json(await answerQuestion(context, request.signal), { headers })
  } catch (error) {
    console.error("Unable to load Copilot evidence", error)
    return invalid("The Copilot could not read evidence for this time. Try the question again.", 503)
  }
}
