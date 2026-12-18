import { useState } from "react";
import { api } from "../shared/api";
import type { Course } from "../shared/types";

type SyncResult = {
  connected_as: string;
  imported_courses: number;
  imported_assignments: number;
  courses: Course[];
  notice: string;
};

export default function MoodleConnect({ onImported }: { onImported: () => void }) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<SyncResult | null>(null);
  const [error, setError] = useState("");

  const sync = async () => {
    setBusy(true);
    setError("");
    try {
      const imported = await api.moodleSync();
      setResult(imported);
      onImported();
    } catch (e) {
      setResult(null);
      setError(String(e).replace(/^Error:\s*/, ""));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" style={{ margin: "18px 0" }}>
      <h3>Connect your JKU Moodle courses</h3>
      <p className="small muted">Sync course outlines and assignments to focus your learning map. Credentials stay on the backend and are never shown in this page.</p>
      <button disabled={busy} onClick={sync}>{busy ? "Connecting…" : result ? "Sync again" : "Connect Moodle"}</button>
      {error && <p className="small" style={{ color: "var(--warn)" }}>{error}</p>}
      {result && (
        <div>
          <p><b>Connected as {result.connected_as}</b> · {result.imported_courses} courses · {result.imported_assignments} assignments</p>
          {result.courses.length > 0 ? (
            <ul>{result.courses.map((course) => <li key={course.id}>{course.title} <span className="small muted">· {course.assignments.length} assignments · {course.concept_ids.length} mapped topics</span></li>)}</ul>
          ) : <p className="small muted">No current courses were returned by Moodle.</p>}
          <p className="small muted">{result.notice}</p>
        </div>
      )}
      <details className="small muted">
        <summary>Secret file setup</summary>
        <p>Set <code>MOODLE_CREDENTIALS_FILE</code> in the app’s local environment to a private JSON file outside the repository. It must contain <code>{'{"username":"…","password":"…"}'}</code>. Restrict the file to your OS account (for example, mode <code>600</code>). The backend reads it only when you click Connect.</p>
        <p>If JKU disables Moodle’s mobile web-service, the connection will report that the service is unavailable.</p>
      </details>
    </section>
  );
}
