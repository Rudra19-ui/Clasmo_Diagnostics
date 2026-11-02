import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import Footer from '../../components/Footer';
import Layout from '../../components/Layout';
import { api } from '../../services/api';

const CATEGORY_THEMES = {
  'Clinical Pathology': { accent: '#2f7dd1', bg: '#eaf4ff', icon: 'tubes' },
  Haematology: { accent: '#d6455d', bg: '#fdecef', icon: 'cells' },
  'Clinical Biochemistry': { accent: '#1f5fbf', bg: '#e8f0ff', icon: 'flask' },
  Histopathology: { accent: '#7b4fcf', bg: '#f3ecff', icon: 'tissue' },
  Microbiology: { accent: '#2f9e6b', bg: '#e8f8ef', icon: 'petri' },
  Serology: { accent: '#c97a2b', bg: '#fff4e8', icon: 'tube' },
  'Biochemical Genetics': { accent: '#5b6bd6', bg: '#eef0ff', icon: 'gene' },
  Cytogenetics: { accent: '#c44f8a', bg: '#fceef5', icon: 'division' },
  'Molecular Diagnostics': { accent: '#1aa0b0', bg: '#e7f8fa', icon: 'molecule' },
};

const DEFAULT_THEME = { accent: '#3d6ea8', bg: '#eef4fb', icon: 'generic' };

function CategoryIcon({ type, color }) {
  const stroke = color;
  const common = {
    width: 28,
    height: 28,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke,
    strokeWidth: 1.7,
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    'aria-hidden': true,
  };

  if (type === 'tubes') {
    return (
      <svg {...common}>
        <path d="M7 3v8a3 3 0 006 0V3" />
        <path d="M7 11h6" />
        <path d="M15 3v10a3 3 0 006 0V3" />
        <path d="M15 13h6" />
      </svg>
    );
  }
  if (type === 'cells') {
    return (
      <svg {...common}>
        <circle cx="9" cy="11" r="3.2" />
        <circle cx="15" cy="9" r="2.5" />
        <circle cx="14.5" cy="15" r="2.2" />
      </svg>
    );
  }
  if (type === 'flask') {
    return (
      <svg {...common}>
        <path d="M10 3h4v6l4 8a3 3 0 01-2.7 4H8.7A3 3 0 016 17l4-8V3z" />
        <path d="M9 14h6" />
      </svg>
    );
  }
  if (type === 'tissue') {
    return (
      <svg {...common}>
        <path d="M12 3l7 4v6c0 4-3 7-7 8-4-1-7-4-7-8V7l7-4z" />
        <circle cx="12" cy="12" r="2.2" />
      </svg>
    );
  }
  if (type === 'petri') {
    return (
      <svg {...common}>
        <circle cx="12" cy="12" r="8" />
        <circle cx="9" cy="10" r="1.4" />
        <circle cx="14" cy="13" r="1.8" />
        <circle cx="11" cy="15" r="1.1" />
      </svg>
    );
  }
  if (type === 'tube') {
    return (
      <svg {...common}>
        <path d="M10 3h4v9a3 3 0 11-6 0V3z" />
        <path d="M10 12h4" />
      </svg>
    );
  }
  if (type === 'gene') {
    return (
      <svg {...common}>
        <path d="M7 5c4 4 6 6 10 14" />
        <path d="M17 5C13 9 11 11 7 19" />
        <path d="M8.5 9.5h7" />
        <path d="M8.5 14.5h7" />
      </svg>
    );
  }
  if (type === 'division') {
    return (
      <svg {...common}>
        <circle cx="9" cy="12" r="4" />
        <circle cx="15" cy="12" r="4" />
      </svg>
    );
  }
  if (type === 'molecule') {
    return (
      <svg {...common}>
        <circle cx="12" cy="12" r="2.4" />
        <circle cx="6" cy="7" r="1.8" />
        <circle cx="18" cy="7" r="1.8" />
        <circle cx="6" cy="17" r="1.8" />
        <circle cx="18" cy="17" r="1.8" />
        <path d="M10.2 10.5L7.4 8.2M13.8 10.5l2.8-2.3M10.2 13.5L7.4 15.8M13.8 13.5l2.8 2.3" />
      </svg>
    );
  }
  return (
    <svg {...common}>
      <rect x="4" y="4" width="16" height="16" rx="3" />
      <path d="M8 12h8M12 8v8" />
    </svg>
  );
}

function themeFor(name) {
  return CATEGORY_THEMES[name] || DEFAULT_THEME;
}

export default function TestCategory() {
  const [categories, setCategories] = useState([]);
  const [allTests, setAllTests] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [newCategoryName, setNewCategoryName] = useState('');
  const [testSearch, setTestSearch] = useState('');
  const [addSearch, setAddSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const selected = useMemo(
    () => categories.find((c) => c.id === selectedId) || null,
    [categories, selectedId],
  );

  const categoryTests = useMemo(() => {
    if (!selectedId) return [];
    const q = testSearch.trim().toLowerCase();
    return allTests
      .filter((t) => t.category === selectedId)
      .filter((t) => {
        if (!q) return true;
        return (
          t.name?.toLowerCase().includes(q)
          || t.short_name?.toLowerCase().includes(q)
          || t.test_code?.toLowerCase().includes(q)
        );
      });
  }, [allTests, selectedId, testSearch]);

  const addCandidates = useMemo(() => {
    if (!selectedId) return [];
    const q = addSearch.trim().toLowerCase();
    if (q.length < 1) return [];
    return allTests
      .filter((t) => t.category !== selectedId)
      .filter((t) => (
        t.name?.toLowerCase().includes(q)
        || t.short_name?.toLowerCase().includes(q)
        || t.test_code?.toLowerCase().includes(q)
      ))
      .slice(0, 20);
  }, [allTests, selectedId, addSearch]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [cats, tests] = await Promise.all([
        api.getTestCategories(),
        api.getTests(),
      ]);
      const catRows = Array.isArray(cats) ? cats : [];
      setCategories(catRows);
      setAllTests(Array.isArray(tests) ? tests : []);
      setSelectedId((prev) => {
        if (prev && catRows.some((c) => c.id === prev)) return prev;
        return catRows[0]?.id ?? null;
      });
    } catch (err) {
      setError(err.message || 'Unable to load test categories.');
      setCategories([]);
      setAllTests([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const refreshCounts = (tests, cats) => cats.map((cat) => ({
    ...cat,
    test_count: tests.filter((t) => t.category === cat.id).length,
  }));

  const handleCreateCategory = async (event) => {
    event.preventDefault();
    const name = newCategoryName.trim();
    if (!name) {
      setError('Enter a category name.');
      return;
    }
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      const created = await api.createTestCategory({ name });
      setNewCategoryName('');
      setCategories((prev) => refreshCounts(allTests, [...prev, created]).sort((a, b) => a.name.localeCompare(b.name)));
      setSelectedId(created.id);
      setSuccess(`Category "${created.name}" added.`);
    } catch (err) {
      setError(err.message || 'Unable to add category.');
    } finally {
      setSaving(false);
    }
  };

  const assignTest = async (test, categoryId) => {
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      const updated = await api.updateTest(test.id, { category: categoryId });
      setAllTests((prev) => {
        const next = prev.map((row) => (
          row.id === test.id
            ? {
              ...row,
              category: updated.category ?? categoryId,
              category_name: updated.category_name
                ?? categories.find((c) => c.id === categoryId)?.name
                ?? null,
            }
            : row
        ));
        setCategories((cats) => refreshCounts(next, cats));
        return next;
      });
      setAddSearch('');
      const catName = categories.find((c) => c.id === categoryId)?.name || 'category';
      setSuccess(categoryId
        ? `"${test.name}" added to ${catName}.`
        : `"${test.name}" removed from category.`);
    } catch (err) {
      setError(err.message || 'Unable to update test category.');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteCategory = async () => {
    if (!selected) return;
    if (Number(selected.test_count || 0) > 0) {
      setError('Remove or reassign tests in this category before deleting it.');
      return;
    }
    if (!window.confirm(`Delete category "${selected.name}"?`)) return;
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      await api.deleteTestCategory(selected.id);
      setCategories((prev) => prev.filter((c) => c.id !== selected.id));
      setSelectedId(null);
      setSuccess(`Category "${selected.name}" deleted.`);
    } catch (err) {
      setError(err.message || 'Unable to delete category.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Layout activePage="administration">
      <main className="dash-main admin-content-main">
        <nav className="breadcrumb" aria-label="Breadcrumb">
          <ul>
            <li><Link to="/search">Home</Link></li>
            <li><Link to="/admin">Administration</Link></li>
            <li>Test Mgmt</li>
            <li>Test Category</li>
          </ul>
        </nav>

        <section className="test-category-page">
          <div className="admin-module-header">
            <div>
              <p className="admin-module-category">TEST MGMT</p>
              <h2>Test Category</h2>
              <p className="admin-module-desc">Clinical test categories. Select a type, then add tests into it.</p>
            </div>
            <Link to="/admin" className="btn-outline btn-sm">← Back to Administration</Link>
          </div>

          <form className="test-category-add-form" onSubmit={handleCreateCategory}>
            <label htmlFor="new-test-category">Add category type</label>
            <div className="test-category-add-row">
              <input
                id="new-test-category"
                type="text"
                value={newCategoryName}
                onChange={(e) => setNewCategoryName(e.target.value)}
                placeholder="e.g. Immunology"
                disabled={saving}
              />
              <button type="submit" className="btn-blue btn-sm" disabled={saving}>
                {saving ? 'Saving…' : 'Add Type'}
              </button>
            </div>
          </form>

          {error && <p className="change-password-message error" role="alert">{error}</p>}
          {success && <p className="change-password-message success" role="status">{success}</p>}

          {loading ? (
            <p className="empty-msg">Loading categories…</p>
          ) : (
            <div className="test-category-grid" role="list">
              {categories.map((cat) => {
                const theme = themeFor(cat.name);
                const active = cat.id === selectedId;
                return (
                  <button
                    key={cat.id}
                    type="button"
                    role="listitem"
                    className={`test-category-card${active ? ' is-active' : ''}`}
                    style={{
                      '--tc-accent': theme.accent,
                      '--tc-bg': theme.bg,
                    }}
                    onClick={() => {
                      setSelectedId(cat.id);
                      setTestSearch('');
                      setAddSearch('');
                      setError('');
                      setSuccess('');
                    }}
                  >
                    <span className="test-category-card-icon" style={{ color: theme.accent }}>
                      <CategoryIcon type={theme.icon} color={theme.accent} />
                    </span>
                    <span className="test-category-card-body">
                      <span className="test-category-card-name">{cat.name}</span>
                      <span className="test-category-card-count">
                        {Number(cat.test_count || 0)} test{Number(cat.test_count || 0) === 1 ? '' : 's'}
                      </span>
                    </span>
                  </button>
                );
              })}
            </div>
          )}

          {selected && !loading && (
            <div className="test-category-detail">
              <div className="test-category-detail-head">
                <div>
                  <h2>{selected.name}</h2>
                  <p>Tests assigned to this category</p>
                </div>
                <button
                  type="button"
                  className="btn-outline btn-sm"
                  onClick={handleDeleteCategory}
                  disabled={saving || Number(selected.test_count || 0) > 0}
                  title={Number(selected.test_count || 0) > 0 ? 'Reassign tests before deleting' : 'Delete category'}
                >
                  Delete type
                </button>
              </div>

              <div className="test-category-assign">
                <label htmlFor="add-test-to-category">Add test to this category</label>
                <input
                  id="add-test-to-category"
                  type="search"
                  value={addSearch}
                  onChange={(e) => setAddSearch(e.target.value)}
                  placeholder="Search test name, code, or short name…"
                  disabled={saving}
                />
                {addSearch.trim() && (
                  <ul className="test-category-add-list">
                    {addCandidates.length === 0 && (
                      <li className="empty-msg">No matching tests to add.</li>
                    )}
                    {addCandidates.map((test) => (
                      <li key={test.id}>
                        <div>
                          <strong>{test.name}</strong>
                          <span>
                            {[test.test_code, test.category_name || 'Uncategorized']
                              .filter(Boolean)
                              .join(' · ')}
                          </span>
                        </div>
                        <button
                          type="button"
                          className="btn-blue btn-sm"
                          disabled={saving}
                          onClick={() => assignTest(test, selected.id)}
                        >
                          Add
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="test-category-tests">
                <div className="test-category-tests-toolbar">
                  <input
                    type="search"
                    value={testSearch}
                    onChange={(e) => setTestSearch(e.target.value)}
                    placeholder="Filter tests in category…"
                  />
                </div>
                <div className="data-table-wrap">
                  <div className="data-table-scroll">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Test Name</th>
                          <th>Code</th>
                          <th>Sample</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {categoryTests.length === 0 && (
                          <tr>
                            <td colSpan={4} className="empty-msg">
                              No tests in this category yet. Search above to add one.
                            </td>
                          </tr>
                        )}
                        {categoryTests.map((test) => (
                          <tr key={test.id}>
                            <td>{test.name}</td>
                            <td>{test.test_code || '—'}</td>
                            <td>{test.sample_type || '—'}</td>
                            <td>
                              <button
                                type="button"
                                className="btn-outline btn-sm"
                                disabled={saving}
                                onClick={() => assignTest(test, null)}
                              >
                                Remove
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>
      </main>
      <Footer />
    </Layout>
  );
}
