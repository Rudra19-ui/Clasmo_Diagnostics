/** Report preview with automatic HTML download (`download=1`). */
export function reportPreviewUrl(registrationId, { letterhead = true, download = true } = {}) {
  const params = new URLSearchParams({ id: String(registrationId) });
  if (!letterhead) params.set('letterhead', '0');
  if (download) params.set('download', '1');
  return `/clinical/report-preview?${params.toString()}`;
}

export function canDownloadReportRow(row, { franchiseUser = false } = {}) {
  if (!row?.id) return false;
  if (!franchiseUser) return true;
  const status = String(row.status || '').trim();
  if (status === 'Result Ready' || status === 'Printed') return true;
  const progress = String(row.report_progress || '').trim();
  const match = progress.match(/^(\d+)\s*\/\s*(\d+)$/);
  if (match && Number(match[1]) >= Number(match[2]) && Number(match[2]) > 0) return true;
  return false;
}