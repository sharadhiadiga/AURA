import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, Save, Trash2 } from "lucide-react";
import { exportResearchCsv } from "../api/endpoints";
import { ConfirmDialog } from "../components/common/ConfirmDialog";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { GATE_LIMITS, SUPPORTED_REGIONS } from "../config/constants";
import { useIntervention } from "../state/InterventionContext";
import { useSession } from "../state/SessionContext";
import type { ConsentsPayload } from "../types/api";

export function SettingsScreen() {
  const { session, updateConsents, updateSettings, deleteMyData, clearSession } = useSession();
  const { resetAllFlowState } = useIntervention();
  const navigate = useNavigate();

  const [consents, setConsents] = useState<ConsentsPayload>(
    () =>
      session?.consents || {
        camera: false,
        microphone: false,
        text: true,
        behavior: false,
        store_text: false,
        research_use: false,
      },
  );
  const [region, setRegion] = useState(session?.region || "GLOBAL");
  const [autoGate, setAutoGate] = useState(session?.gateOverride === null);
  const [gateVal, setGateVal] = useState(session?.gateOverride ?? GATE_LIMITS.default);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  if (!session) return null;

  async function handleSaveConsents() {
    setError(null);
    setStatusMsg(null);
    setSaving(true);
    try {
      await updateConsents(consents);
      setStatusMsg("Consents updated. Revocations take effect immediately.");
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveSettings() {
    setError(null);
    setStatusMsg(null);
    setSaving(true);
    try {
      await updateSettings({
        region,
        gate_override: autoGate ? null : gateVal,
      });
      setStatusMsg("Settings saved.");
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  async function handleExportCsv() {
    if (!session) return;
    setError(null);
    try {
      const csv = await exportResearchCsv(session.token, clearSession);
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "aura_research_export.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setStatusMsg("Anonymized research CSV downloaded.");
    } catch (err) {
      setError(err);
    }
  }

  async function handleDeleteAll() {
    setDeleting(true);
    setError(null);
    try {
      await deleteMyData();
      resetAllFlowState();
      setConfirmDeleteOpen(false);
      navigate("/welcome", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <section aria-labelledby="settings-heading" style={{ maxWidth: "820px", margin: "0 auto", display: "grid", gap: "1.25rem" }}>
      <h1 id="settings-heading" style={{ margin: 0, fontSize: "1.65rem" }}>
        Privacy &amp; Settings
      </h1>

      <ErrorBanner error={error} />
      {statusMsg && (
        <div role="status" className="aura-card-subtle" style={{ borderColor: "var(--accent-teal)", color: "var(--accent-teal)" }}>
          {statusMsg}
        </div>
      )}

      <div className="aura-card" style={{ display: "grid", gap: "0.85rem" }}>
        <h2 style={{ margin: 0, fontSize: "1.15rem" }}>Sensor &amp; Data Consents</h2>
        {(
          [
            ["camera", "Camera (Facial Expression)"],
            ["microphone", "Microphone (Voice Tone)"],
            ["text", "Text Check-in"],
            ["store_text", "Store typed text in history (opt-in)"],
            ["research_use", "Allow anonymized research CSV export"],
          ] as const
        ).map(([key, label]) => (
          <label
            key={key}
            className="aura-card-subtle"
            style={{ display: "flex", justifyContent: "space-between", alignItems: "center", cursor: "pointer" }}
          >
            <span>{label}</span>
            <input
              type="checkbox"
              checked={consents[key]}
              disabled={key === "store_text" && !consents.text}
              onChange={(e) =>
                setConsents((c) => {
                  const next = { ...c, [key]: e.target.checked };
                  if (key === "text" && !e.target.checked) next.store_text = false;
                  return next;
                })
              }
              style={{ width: "1.15rem", height: "1.15rem", accentColor: "var(--accent-teal)" }}
            />
          </label>
        ))}
        <div>
          <button type="button" className="aura-btn aura-btn-teal" disabled={saving} onClick={handleSaveConsents}>
            <Save size={16} aria-hidden="true" />
            <span>Save Consents</span>
          </button>
        </div>
      </div>

      <div className="aura-card" style={{ display: "grid", gap: "0.85rem" }}>
        <h2 style={{ margin: 0, fontSize: "1.15rem" }}>Helpline Region &amp; Confidence Gate</h2>
        <label style={{ display: "grid", gap: "0.35rem" }}>
          <span>Helpline Region</span>
          <select
            value={region}
            onChange={(e) => setRegion(e.target.value)}
            style={{
              padding: "0.55rem 0.75rem",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border-strong)",
              background: "var(--bg-surface-solid)",
            }}
          >
            {SUPPORTED_REGIONS.map((r) => (
              <option key={r.code} value={r.code}>
                {r.label}
              </option>
            ))}
          </select>
        </label>

        <label style={{ display: "flex", alignItems: "center", gap: "0.55rem", cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={autoGate}
            onChange={(e) => setAutoGate(e.target.checked)}
            style={{ accentColor: "var(--accent-teal)" }}
          />
          <span>Use automatic per-user confidence gate calibration (default 0.60)</span>
        </label>

        {!autoGate && (
          <label style={{ display: "grid", gap: "0.35rem" }}>
            <span className="tabular-nums">Manual Gate Override: {gateVal.toFixed(2)}</span>
            <input
              type="range"
              min={GATE_LIMITS.min}
              max={GATE_LIMITS.max}
              step={0.05}
              value={gateVal}
              onChange={(e) => setGateVal(parseFloat(e.target.value))}
              style={{ accentColor: "var(--accent-teal)" }}
            />
          </label>
        )}

        <div>
          <button type="button" className="aura-btn aura-btn-secondary" disabled={saving} onClick={handleSaveSettings}>
            <Save size={16} aria-hidden="true" />
            <span>Save Region &amp; Gate</span>
          </button>
        </div>
      </div>

      <div className="aura-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
        <div>
          <h2 style={{ margin: "0 0 0.25rem", fontSize: "1.1rem" }}>Research Export &amp; Account Deletion</h2>
          <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--text-muted)" }}>
            Export requires active research_use consent. Deleting your data removes all records permanently.
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className="aura-btn aura-btn-secondary"
            disabled={!session.consents.research_use}
            onClick={handleExportCsv}
          >
            <Download size={16} aria-hidden="true" />
            <span>Export Research CSV</span>
          </button>
          <button
            type="button"
            className="aura-btn aura-btn-danger"
            onClick={() => setConfirmDeleteOpen(true)}
          >
            <Trash2 size={16} aria-hidden="true" />
            <span>Delete All My Data</span>
          </button>
        </div>
      </div>

      <ConfirmDialog
        open={confirmDeleteOpen}
        title="Delete all your AURA data?"
        description="This permanently deletes your pseudonymous account, consents, check-in history, interventions, and preferences from the server and clears this browser session."
        confirmLabel="Yes, Delete Everything"
        danger
        busy={deleting}
        onConfirm={handleDeleteAll}
        onCancel={() => setConfirmDeleteOpen(false)}
      />
    </section>
  );
}
