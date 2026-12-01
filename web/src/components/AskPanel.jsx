// FR7. Ask the agent a question in plain English ("quiet private rooms under $120 in
// Queens?"). Show the answer and, under it, the tool calls the agent made, so the user
// can see which data the answer came from. Data: ask(question) -> {answer, tool_calls}.
// Owner of the agent: Minqi Peng (package G); this panel is part of package H.
//
// Each question is answered on its own (the API keeps no chat history); earlier questions
// stay on screen, newest first. Answers take several seconds (one Gemini call per step).
import { Fragment, useState } from "react";
import { ask } from "../api.js";

const EXAMPLES = [
  "Quiet private rooms under $120 for a one-month stay?",
  "How many noise complaints did Bed Stuy have?",
  "Which Brooklyn neighborhoods have the lowest registration share?",
];

// What each agent tool reads, in words (tool names are in src/nycstay/api/agent.py).
const TOOL_LABELS = {
  rank_neighbourhoods: "Ranked neighborhoods",
  neighbourhood_profile: "Neighborhood profile",
  search_listings: "Searched listings",
  listing_detail: "Listing detail",
  registration_share: "Registration share",
};

const MIN_LENGTH = 3; // AskRequest in api/schemas.py
const MAX_LENGTH = 500;

// The agent writes light Markdown: **bold**, *italic* and "* " / "- " bullet lines. Render
// just that as React elements (never as HTML, so the answer can't inject markup).
function inline(text) {
  return text.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/g).map((piece, i) => {
    if (/^\*\*[^*]+\*\*$/.test(piece)) return <strong key={i}>{piece.slice(2, -2)}</strong>;
    if (/^\*[^*\s][^*]*\*$/.test(piece)) return <em key={i}>{piece.slice(1, -1)}</em>;
    return <Fragment key={i}>{piece}</Fragment>;
  });
}

function Answer({ text }) {
  const blocks = [];
  for (const raw of text.split("\n")) {
    const line = raw.trimEnd();
    // The API already tidies answers (agent.tidy_answer); headings and numbered lists are
    // handled here too in case one slips through.
    const heading = line.match(/^\s*#{1,6}\s+(.*?)\s*#*$/);
    if (heading) {
      blocks.push({ type: "p", text: `**${heading[1].replaceAll("**", "")}**` });
      continue;
    }
    const bullet = line.match(/^(\s*)(?:[*+•-]|\d{1,2}[.)])\s+(.*)$/);
    if (bullet) {
      const depth = bullet[1].length >= 2 ? 1 : 0;
      const last = blocks.at(-1);
      const item = { depth, text: bullet[2] };
      if (last?.type === "list") last.items.push(item);
      else blocks.push({ type: "list", items: [item] });
    } else if (line.trim()) {
      blocks.push({ type: "p", text: line.trim() });
    }
  }
  return (
    <div className="ask-answer">
      {blocks.map((block, i) => block.type === "p"
        ? <p key={i}>{inline(block.text)}</p>
        : (
          <ul key={i}>
            {block.items.map((item, j) => (
              <li key={j} className={item.depth ? "nested" : undefined}>{inline(item.text)}</li>
            ))}
          </ul>
        ))}
    </div>
  );
}

function formatArgs(args = {}) {
  return Object.entries(args)
    .map(([key, value]) => `${key}=${typeof value === "string" ? `"${value}"` : value}`)
    .join(", ");
}

function ToolCalls({ calls }) {
  if (!calls?.length) {
    return <p className="muted">Answered without looking anything up.</p>;
  }
  return (
    <details className="ask-tools">
      <summary>Data used: {calls.length} {calls.length === 1 ? "lookup" : "lookups"}</summary>
      <ol>
        {calls.map((call, i) => (
          <li key={i} className={call.error ? "failed" : undefined}>
            <strong>{TOOL_LABELS[call.name] ?? call.name}</strong>{" "}
            <code>{call.name}({formatArgs(call.args)})</code>{" "}
            <span className="muted">
              {call.error ? `error: ${call.error}`
                : `${call.rows} ${call.rows === 1 ? "row" : "rows"}`}
            </span>
          </li>
        ))}
      </ol>
    </details>
  );
}

export default function AskPanel() {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState([]); // newest first: {id, question, answer?, tool_calls?, error?}
  const [busy, setBusy] = useState(false);

  const trimmed = question.trim();
  const canAsk = !busy && trimmed.length >= MIN_LENGTH;

  async function submit(text) {
    const q = text.trim();
    if (busy || q.length < MIN_LENGTH) return;
    const id = Date.now();
    setBusy(true);
    setQuestion("");
    setTurns((current) => [{ id, question: q, pending: true }, ...current]);
    let update;
    try {
      const reply = await ask(q);
      update = { answer: reply.answer, tool_calls: reply.tool_calls ?? [] };
    } catch (err) {
      update = {
        error: err.status === 503 ? `The agent is off: ${err.message}`
          : err.status === 502 ? `Gemini did not answer (${err.message}). Try again in a moment.`
            : err.message || "Something went wrong.",
      };
    }
    setTurns((current) => current.map((turn) =>
      turn.id === id ? { id, question: q, ...update } : turn));
    setBusy(false);
  }

  return (
    <section className="panel ask-panel" aria-label="Ask the agent">
      <h2>Ask about the data</h2>
      <p className="muted">
        An AI agent (Gemini) answers from our listings and 311 data and shows which lookups it
        made. Each question is answered on its own. Answers take a few seconds.
      </p>
      <form className="ask-form" onSubmit={(event) => { event.preventDefault(); submit(question); }}>
        <input
          type="text"
          value={question}
          maxLength={MAX_LENGTH}
          placeholder="e.g. Quiet private rooms under $120 in Queens?"
          aria-label="Your question"
          onChange={(event) => setQuestion(event.target.value)}
        />
        <button type="submit" disabled={!canAsk}>{busy ? "Thinking…" : "Ask"}</button>
      </form>
      <div className="ask-examples">
        <span className="muted">Try:</span>
        {EXAMPLES.map((example) => (
          <button key={example} type="button" disabled={busy} onClick={() => submit(example)}>
            {example}
          </button>
        ))}
      </div>
      <div className="ask-turns" aria-live="polite">
        {turns.map((turn) => (
          <article key={turn.id} className="ask-turn">
            <p className="ask-question">{turn.question}</p>
            {turn.pending && <p className="muted" role="status">Looking it up… (usually 5–15 s)</p>}
            {turn.error && <p className="app-error" role="alert">{turn.error}</p>}
            {turn.answer != null && (
              <>
                <Answer text={turn.answer} />
                <ToolCalls calls={turn.tool_calls} />
              </>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
