import { ROLES } from './roles';

/** Workflow modules shown only to Super Admin inside Administration. */
export const SUPER_ADMIN_WORKFLOW_COLUMNS = [
  {
    id: 'registration-sections',
    title: 'Registration Sections',
    roles: [ROLES.SUPER_ADMIN],
    links: [
      { href: '/entry/new', label: 'New Entry' },
      { href: '/entry/list', label: 'Edit Entry' },
      { href: '/entry/test-addition', label: 'Test Addition' },
      { href: '/reports-section/all', label: 'All Reports' },
      { href: '/reports-section/search', label: 'Search Reports' },
    ],
  },
  {
    id: 'notifications',
    title: 'Notifications',
    roles: [ROLES.SUPER_ADMIN],
    links: [
      { href: '/notifications/find-barcode', label: 'Find Barcode' },
      { href: '/notifications/clinical-history', label: 'Clinical History' },
      { href: '/notifications/test-cancellation', label: 'Test Cancellation' },
      { href: '/hold-tests', label: 'Hold Tests' },
      { href: '/sample-rejection', label: 'Rejection' },
    ],
  },
];

/** Franchise tools in Administration for Super Admin and Admin. */
export const FRANCHISE_ADMIN_COLUMN = {
  id: 'franchise-management',
  title: 'Franchise',
  roles: [ROLES.SUPER_ADMIN, ROLES.ADMIN],
  links: [
    { href: '/admin/list-franchisee', label: 'List Franchisee' },
    { href: '/admin/add-franchisee', label: 'Add Franchisee' },
    { href: '/admin/franchise-bulk-pricing', label: 'Franchise Pricing' },
    { href: '/admin/franchise-transfer-pricing', label: 'Transfer Price' },
    {
      href: '/admin/franchise-pricing-credits',
      label: 'Franchise Credits',
    },
  ],
};

/** Paths that keep the Administration sidebar open for Super Admin. */
export const SUPER_ADMIN_ADMIN_SHELL_PATHS = [
  '/sample-scan',
  '/entry',
  '/barcode-link',
  '/registration',
  '/reports-section',
  '/notifications/find-barcode',
  '/notifications/clinical-history',
  '/notifications/test-cancellation',
  '/hold-tests',
  '/sample-rejection',
  '/admin/list-franchisee',
  '/admin/add-franchisee',
  '/admin/franchise-bulk-pricing',
  '/admin/franchise-transfer-pricing',
  '/admin/franchise-pricing-credits',
];

export function isSuperAdminAdminShellPath(pathname = '') {
  return SUPER_ADMIN_ADMIN_SHELL_PATHS.some(
    (path) => pathname === path || pathname.startsWith(`${path}/`),
  );
}

export const ADMIN_COLUMNS = [
  ...SUPER_ADMIN_WORKFLOW_COLUMNS,
  FRANCHISE_ADMIN_COLUMN,
  {
    id: 'user-management',
    title: 'User Management',
    links: [
      { slug: 'user-lock-management', label: 'User Lock Management' },
      { slug: 'user-management', label: 'User Management' },
      { slug: 'role-management', label: 'Role Management' },
      { slug: 'change-password', label: 'Change Password' },
      { slug: 'membership', label: 'Membership' },
      { slug: 'crm', label: 'CRM' },
      { slug: 'qc-report', label: 'QC Report' },
      { slug: 'collection-center-boy', label: 'Collection Center Boy' },
      { slug: 'icmr-batches', label: 'ICMR Batches' },
      { slug: 'discount-reason', label: 'Discount Reason' },
      { slug: 'discount-authority', label: 'Discount Authority' },
      { slug: 'whatsapp-logger', label: 'WhatsApp Logger' },
    ],
  },
  {
    id: 'lab-management',
    title: 'Lab Management',
    links: [
      { slug: 'collection-center-management', label: 'Collection Center Management' },
      { slug: 'doctor-management', label: 'Doctor Management' },
      { slug: 'patient-management', label: 'Patient Management' },
      { slug: 'lab-configuration', label: 'Lab Configuration' },
      { slug: 'services-in-area', label: 'Services In Area' },
      { slug: 'download-offline-data', label: 'Download offline data' },
      { slug: 'checklist', label: 'CheckList' },
      { slug: 'create-activity', label: 'Create Activity' },
      { slug: 'activities', label: 'Activities' },
      { slug: 'machine-mapping', label: 'Machine Mapping' },
      { slug: 'area-master', label: 'Area Master' },
      { slug: 'sales-reference-master', label: 'Sales Reference Master' },
    ],
  },
  {
    id: 'accounting',
    title: 'Accounting',
    links: [
      { slug: 'lab-accounting', label: 'Lab Accounting' },
      { slug: 'billing', label: 'Billing' },
      { slug: 'rate-master', label: 'Rate Master' },
    ],
  },
  {
    id: 'test-mgmt',
    title: 'Test Mgmt',
    links: [
      {
        slug: 'add-test-with-parameters',
        label: 'Add Test With Parameters',
        href: '/portfolio/sample-report?create=1',
      },
      {
        slug: 'remove-test-with-parameters',
        label: 'Remove Test',
        href: '/portfolio/sample-report?edit=1',
      },
      { slug: 'test-details', label: 'Test Details' },
      { slug: 'test-category', label: 'Test Category' },
      { slug: 'test-profile', label: 'Test Profile', href: '/portfolio/test-profile' },
      { slug: 'upload-special-offers', label: 'Upload Special Offers' },
      { slug: 'machine-interface', label: 'Machine Interface' },
      { slug: 'outsource-lab', label: 'OutSource Lab' },
      { slug: 'external-test-mapping', label: 'External Test Mapping' },
    ],
  },
];

export function getAdminPath(slug) {
  return `/admin/${slug}`;
}

export function getAllAdminModules() {
  return ADMIN_COLUMNS.flatMap((column) =>
    column.links.map((link) => ({
      ...link,
      columnId: column.id,
      columnTitle: column.title,
      path: link.href || getAdminPath(link.slug),
    })),
  );
}
