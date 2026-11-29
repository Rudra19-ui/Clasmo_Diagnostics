import { useMemo, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import PatientStatusBadge from '../dashboard/PatientStatusBadge';
import { useAuth } from '../../context/AuthContext';
import {
  WORKFLOW_STAGE_ORDER,
  enrichRegistrationWithWorkflow,
  getWorkflowStageMeta,
  summarizeWorkflowStages,
} from '../../utils/patientWorkflowStatus';
import { canDownloadReportRow, reportPreviewUrl } from '../../utils/reportDownload';
import { getReportSectionPaths } from '../../utils/reportSection';
import { FRANCHISE_ROLES } from '../../utils/roles';

function formatTestsList(tests) {
  const names = Array.isArray(tests)
    ? tests
    : String(tests || '').split(',').map((item) => item.trim()).filter(Boolean);
  if (!names.length) return '—';
  return (
    <ol className="report-section-test-list">
      {names.map((name) => (
        <li key={name}>{name}</li>
      ))}
    </ol>
  );
}

export default function ReportSectionTable({
  rows,
  loading,
  emptyMessage,
  from = 'all',
  showLegend = true,
  linkPatient = true,
  onSelectPatient = null,
  selectedPatientId = null,
}) {
  const location = useLocation();
  const { user } = useAuth();
  const isFranchise = FRANCHISE_ROLES.includes(user?.role);
  const legendVisible = showLegend && !isFranchise;
  const reportPaths = getReportSectionPaths(location.pathname);
  const [selected, setSelected] = useState(() => new Set());

  const enrichedRows = useMemo(
    () => rows.map(enrichRegistrationWithWorkflow),
    [rows],
  );

  const stageCounts = useMemo(
    () => summarizeWorkflowStages(rows),
    [rows],
  );

  const allIds = useMemo(() => rows.map((row) => row.id).filter(Boolean), [rows]);

  const toggleAll = (checked) => {
    setSelected(checked ? new Set(allIds) : new Set());
  };

  const toggleRow = (id) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const allSelected = allIds.length > 0 && allIds.every((id) => selected.has(id));

  const legendItems = WORKFLOW_STAGE_ORDER.map((stage) => ({
    stage,
    ...getWorkflowStageMeta(stage),
    count: stageCounts[stage] || 0,
  }));

  return (
    <div className="report-section-table-wrap">
      {legendVisible && rows.length > 0 && (
        <div className="report-section-legend" role="list" aria-label="Status color legend">
          {legendItems.map((item) => (
            <div
              key={item.stage}
              role="listitem"
              className="report-section-legend-item"
              style={{
                '--stage-color': item.color,
                '--stage-bg': item.background,
                '--stage-border': item.border,
              }}
            >
              <span className="report-section-legend-swatch" aria-hidden />
              <span className="report-section-legend-label">{item.shortLabel}</span>
              <span className="report-section-legend-count">{item.count}</span>
            </div>
          ))}
        </div>
      )}

      <table className="report-section-table">
        <thead>
          <tr>
            <th className="report-section-check-col">
              <input
                type="checkbox"
                aria-label="Select all bookings"
                checked={allSelected}
                onChange={(e) => toggleAll(e.target.checked)}
              />
            </th>
            <th>Booking ID</th>
            <th>Patient Name</th>
            <th>Barcodes</th>
            <th>Ref By</th>
            <th>Test Name</th>
            <th>Status</th>
            <th>Download</th>
          </tr>
        </thead>
        <tbody>
          {!loading && rows.length === 0 && (
            <tr>
              <td colSpan={8} className="report-section-empty">{emptyMessage}</td>
            </tr>
          )}
          {enrichedRows.map((row) => {
            const tests = row.tests_list || (row.test_names ? row.test_names.split(', ') : []);
            const patientLabel = row.patient_display
              || row.patient_name
              || '—';
            const registrationId = row.id;
            const canDownload = canDownloadReportRow(row, { franchiseUser: isFranchise });
            return (
              <tr
                key={row.id || row.lab_code}
                className={`report-section-row${selectedPatientId === row.id ? ' report-section-row--selected' : ''}`}
                style={{
                  '--row-bg': row.workflowMeta.background,
                  '--row-border': row.workflowMeta.border,
                }}
              >
                <td className="report-section-check-col">
                  <input
                    type="checkbox"
                    aria-label={`Select booking ${row.lab_code}`}
                    checked={selected.has(row.id)}
                    onChange={() => toggleRow(row.id)}
                  />
                </td>
                <td>{row.lab_code}</td>
                <td>
                  {onSelectPatient ? (
                    <button
                      type="button"
                      className="report-section-patient-link report-section-patient-select"
                      aria-pressed={selectedPatientId === row.id}
                      onClick={() => onSelectPatient(row)}
                    >
                      {patientLabel}
                    </button>
                  ) : linkPatient ? (
                    <Link
                      to={`${reportPaths.detail(row.lab_code)}?from=${from}`}
                      className="report-section-patient-link"
                    >
                      {patientLabel}
                    </Link>
                  ) : (
                    <span className="report-section-patient-link">{patientLabel}</span>
                  )}
                </td>
                <td>{row.barcodes || '—'}</td>
                <td>{row.ref_by || row.patient?.doctor_name || 'Self'}</td>
                <td>{formatTestsList(tests)}</td>
                <td>
                  <PatientStatusBadge stage={row.workflowStage} compact />
                  <span className="report-section-progress">
                    {row.report_progress || row.status || '—'}
                  </span>
                </td>
                <td className="report-section-download-cell">
                  {canDownload ? (
                    <div className="report-section-download-actions">
                      <Link
                        to={reportPreviewUrl(registrationId, { letterhead: true, download: true })}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="report-detail-download-btn"
                        title="Save PDF with Clasmo letterhead"
                      >
                        With Letterhead
                      </Link>
                      <Link
                        to={reportPreviewUrl(registrationId, { letterhead: false, download: true })}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="report-detail-download-btn report-detail-download-btn--plain"
                        title="Save PDF on blank page (no letterhead)"
                      >
                        Without Letterhead
                      </Link>
                    </div>
                  ) : (
                    <span className="report-section-download-na">—</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {rows.length > 0 && (
        <p className="report-section-footer">
          Showing 1 to {rows.length} of {rows.length} entries
        </p>
      )}
    </div>
  );
}
