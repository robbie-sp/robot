export function Pill({ value }: { value: string }) {
  const text = value.replaceAll("_", " ");
  return <span className={`pill ${value}`}>{text.charAt(0).toUpperCase() + text.slice(1)}</span>;
}
