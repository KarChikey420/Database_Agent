import { sql } from "@codemirror/lang-sql";
import CodeMirror from "@uiw/react-codemirror";

const languages = [sql()];

export default function SqlEditor({ value, onChange, dark }: {
  value: string; onChange: (value: string) => void; dark: boolean;
}) {
  return <CodeMirror aria-label="SQL" value={value} onChange={onChange} extensions={languages}
    theme={dark ? "dark" : "light"} height="180px" placeholder="Write SQL or generate it in chat." />;
}
