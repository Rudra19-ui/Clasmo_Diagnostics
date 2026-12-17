import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Footer from '../../components/Footer';
import Layout from '../../components/Layout';
import { api } from '../../services/api';

function toApiDate(value) {
  if (!value) return '';
  const [year, month, day] = value.split('-');
  if (!year || !month || !day) return '';
  return `${day}-${month}-${year}`;
}

function formatBookedAt(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  });
}

function sampleDotClass(sampleType = '') {
  const text = sampleType.toLowerCase();
  if (text.includes('serum')) return 'client-booking-dot--serum';
  if (text.includes('edta')) return 'client-booking-dot--edta';
  if (text.includes('urine')) return 'client-booking-dot--urine';
  if (text.includes('fluor')) return 'client-booking-dot--fluoride';
  return 'client-booking-dot--other';
}

export default function ClientAllBooking() {
  const navigate = useNavigate();
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [openMenu, setOpenMenu] = useState('');
  const [busyKey, setBusyKey] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = {};
      const from = toApiDate(fromDate);
      const to = toApiDate(toDate);
      if (from) params.from_date = from;
      if (to) params.to_date = to;
      const data = await api.listClientAllBookings(params);
      setRows(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.message || 'Could not load bookings for your zone.');
      setRows([]);
    } finally {
      setLoading(false);
    }
  }, [fromDate, toDate]);

  useEffect(() => {
    load();
  }, [load]);

  const rowKey = (row, index) => `${row.registration_id}-${row.barcode || index}`;

  async function receive(row, index) {
    const key = rowKey(row, index);
    setBusyKey(key);
    setError('');
    try {
      await api.updateClientBooking({
        action: 'receive',
        registration_id: row.registration_id,
        barcode: row.barcode,
      });
      setRows((prev) => prev.map((item, itemIndex) => (
        rowKey(item, itemIndex) === key ? { ...item, received: true } : item
      )));
    } catch (err) {
      setError(err.message || 'Could not receive this sample.');
    } finally {
      setBusyKey('');
    }
  }

  async function addComment(row) {
    const note = window.prompt('Add comment for this booking');
    if (!note || !note.trim()) return;
    setError('');
    try {
      await api.updateClientBooking({
        action: 'comment',
        registration_id: row.registration_id,
        comment: note.trim(),
      });
      setOpenMenu('');
    } catch (err) {
      setError(err.message || 'Could not save the comment.');
    }
  }

  return (
    <Layout activePage="client-all-booking">
      <main className="dash-main franchise-module-page">
        <nav className="breadcrumb" aria-label="Breadcrumb">
          <ul>
            <li><Link to="/dashboard">Home</Link></li>
            <li>Client All Booking</li>
          </ul>
        </nav>
        <h2 className="page-heading">Client All Booking</h2>
        <p className="client-booking-note">Bookings from every login in your zone only.</p>

        <section className="franchise-module-panel">
          <div className="franchise-report-filters">
            <label>
              <span>From date</span>
              <input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
            </label>
            <label>
              <span>To date</span>
              <input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </label>
            <button type="button" className="btn-primary" onClick={load} disabled={loading}>
              {loading ? 'Loading…' : 'Apply'}
            </button>
          </div>

          {error && <p className="login-error" role="alert">{error}</p>}

          <div className="client-booking-table-wrap">
            <table className="client-booking-table">
              <thead>
                <tr>
                  <th>SR. NO</th>
                  <th>BOOKING ID (BOOKING TIME)</th>
                  <th>PATIENT NAME</th>
                  <th>SAMPLE TYPE | BARCODE</th>
                  <th>ORDER TEST</th>
                  <th>SOURCE LAB</th>
                  <th>CLIENT CODE</th>
                  <th>ACTION</th>
                </tr>
              </thead>
              <tbody>
                {!loading && rows.length === 0 && (
                  <tr>
                    <td colSpan={8} className="client-booking-empty">No bookings found for your zone.</td>
                  </tr>
                )}
                {rows.map((row, index) => {
                  const key = rowKey(row, index);
                  const menuOpen = openMenu === key;
                  return (
                    <tr key={key}>
                      <td>{String(index + 1).padStart(2, '0')}</td>
                      <td>
                        <strong>{row.lab_code}</strong>
                        <div className="client-booking-sub">{formatBookedAt(row.booked_at)}</div>
                      </td>
                      <td>{row.patient_name}</td>
                      <td>
                        <div className="client-booking-sample">
                          <span className={`client-booking-dot ${sampleDotClass(row.sample_type)}`} />
                          <span>{row.sample_type}</span>
                        </div>
                        <div className="client-booking-barcode">{row.barcode || '—'}</div>
                      </td>
                      <td>{(row.tests || []).join(', ') || '—'}</td>
                      <td>{row.source_lab || '—'}</td>
                      <td>{row.client_code || '—'}</td>
                      <td className="client-booking-actions">
                        <button
                          type="button"
                          className="client-booking-btn client-booking-btn--receive-more"
                          disabled={!row.barcode || row.received || busyKey === key}
                          onClick={() => receive(row, index)}
                        >
                          {row.received ? 'Received' : 'Receive &'}
                        </button>
                        <button
                          type="button"
                          className="client-booking-btn client-booking-btn--receive"
                          disabled={!row.barcode || row.received || busyKey === key}
                          onClick={() => receive(row, index)}
                        >
                          Receive
                        </button>
                        <div className="client-booking-menu-wrap">
                          <button
                            type="button"
                            className="client-booking-menu-btn"
                            aria-label="More actions"
                            onClick={() => setOpenMenu(menuOpen ? '' : key)}
                          >
                            ▾
                          </button>
                          {menuOpen && (
                            <ul className="client-booking-menu">
                              <li>
                                <button
                                  type="button"
                                  onClick={() => navigate(`/search?q=${encodeURIComponent(row.lab_code)}`)}
                                >
                                  Patient info
                                </button>
                              </li>
                              <li>
                                <button type="button" onClick={() => addComment(row)}>Add Comment</button>
                              </li>
                              <li>
                                <button
                                  type="button"
                                  onClick={() => navigate(`/barcode-print?registrationId=${row.registration_id}`)}
                                >
                                  Print Barcode
                                </button>
                              </li>
                            </ul>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      </main>
      <Footer />
    </Layout>
  );
}
