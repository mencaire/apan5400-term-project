// Placeholder used by skeleton components. Delete once every component is built.
export default function Todo({ title, children }) {
  return (
    <div className="todo">
      <strong>{title}</strong>
      <div>{children}</div>
    </div>
  );
}
