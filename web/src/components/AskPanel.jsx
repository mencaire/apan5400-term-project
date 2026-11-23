// FR7. Ask the agent a question in plain English ("quiet private rooms under $120 in
// Queens?"). Show the answer and, under it, the tool calls the agent made, so the user
// can see which data the answer came from. Data: ask(question) -> {answer, tool_calls}.
// Owner of the agent: Minqi Peng (package G); this panel is part of package H.
import Todo from "./Todo.jsx";

// TODO(Jinglin Zhu, package H): build AskPanel; replace the <Todo> placeholder.
export default function AskPanel() {
  return <Todo title="TODO: ask the agent (FR7)">ask(question)</Todo>;
}
