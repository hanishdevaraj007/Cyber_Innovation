/**
 * SafeMode Admin Users Management
 * Filtering, search, and user management functionality
 */

// Toggle company field based on role selection
function toggleCompanyField() {
    const role = document.getElementById('role').value;
    const companyField = document.getElementById('company-field');
    const companySelect = document.getElementById('company_id');

    if (role === 'super_admin') {
        companyField.style.display = 'none';
        companySelect.required = false;
        companySelect.value = '';
    } else {
        companyField.style.display = 'block';
        companySelect.required = true;
    }
}

// Toggle company field in edit modal
function toggleEditCompanyField() {
    const role = document.getElementById('edit-role').value;
    const companyField = document.getElementById('edit-company-field');
    const companySelect = document.getElementById('edit-company_id');

    if (role === 'super_admin') {
        companyField.style.display = 'none';
        companySelect.required = false;
        companySelect.value = '';
    } else {
        companyField.style.display = 'block';
        companySelect.required = true;
    }
}

// Filter users based on role, company, and search
function filterUsers() {
    const roleFilter = document.getElementById('filter-role').value.toLowerCase();
    const companyFilter = document.getElementById('filter-company').value;
    const searchQuery = document.getElementById('search-email').value.toLowerCase();

    const table = document.getElementById('users-table');
    const rows = table.getElementsByTagName('tbody')[0].getElementsByTagName('tr');

    let visibleCount = 0;

    for (let i = 0; i < rows.length; i++) {
        const row = rows[i];
        const role = row.getAttribute('data-role').toLowerCase();
        const company = row.getAttribute('data-company');
        const email = row.getAttribute('data-email');

        let showRow = true;

        // Role filter
        if (roleFilter && role !== roleFilter) {
            showRow = false;
        }

        // Company filter
        if (companyFilter && company !== companyFilter) {
            showRow = false;
        }

        // Search filter
        if (searchQuery && !email.includes(searchQuery)) {
            showRow = false;
        }

        row.style.display = showRow ? '' : 'none';
        if (showRow) visibleCount++;
    }

    // Update badge count
    const badge = document.querySelector('.section-header .badge');
    if (badge) {
        badge.textContent = `${visibleCount} shown`;
    }
}

// Edit user modal
function editUser(userId, email, role, companyId, isActive) {
    const modal = document.getElementById('edit-modal');
    const form = document.getElementById('edit-form');

    // Set form action
    form.action = `/admin/users/${userId}/edit`;

    // Populate fields
    document.getElementById('edit-email').value = email;
    document.getElementById('edit-password').value = '';
    document.getElementById('edit-role').value = role;
    document.getElementById('edit-company_id').value = companyId || '';
    document.getElementById('edit-is_active').checked = isActive;

    // Toggle company field
    toggleEditCompanyField();

    // Show modal
    modal.style.display = 'flex';
}

// Close edit modal
function closeEditModal() {
    const modal = document.getElementById('edit-modal');
    modal.style.display = 'none';
}

// Close modal on outside click
window.onclick = function (event) {
    const modal = document.getElementById('edit-modal');
    if (event.target === modal) {
        closeEditModal();
    }
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function () {
    // Set initial company field visibility
    toggleCompanyField();

    console.log('SafeMode User Management initialized');
});
