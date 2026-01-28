/**
 * SafeMode Dashboard - Real-Time Alert Streaming + Multi-Admin Awareness (Phase 2)
 */

let autoRefreshEnabled = true;
let eventSource = null;
let heartbeatInterval = null;
let onlineUsersInterval = null;

// Initialize on page load
document.addEventListener('DOMContentLoaded', function () {
    console.log('SafeMode Dashboard initialized');

    if (window.location.pathname === '/dashboard') {
        startAlertStream();
        startHeartbeat();
        updateOnlineUsers();
    }

    setTimeout(() => {
        document.querySelectorAll('.flash').forEach(flash => {
            flash.style.transition = 'opacity 0.5s';
            flash.style.opacity = '0';
            setTimeout(() => flash.remove(), 500);
        });
    }, 5000);
});

// ========== PHASE 2: MULTI-ADMIN AWARENESS ==========

function startHeartbeat() {
    sendHeartbeat();
    heartbeatInterval = setInterval(sendHeartbeat, 30000);
}

function sendHeartbeat() {
    const currentPage = window.location.pathname.split('/').pop() || 'dashboard';

    fetch('/api/user/heartbeat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ page: currentPage })
    })
        .then(r => r.json())
        .then(data => console.log('Heartbeat:', data.status))
        .catch(err => console.error('Heartbeat failed:', err));
}

function updateOnlineUsers() {
    fetch('/api/online_users')
        .then(r => r.json())
        .then(data => {
            const users = data.online_users || [];
            document.getElementById('online-count').textContent = users.length;

            const listEl = document.getElementById('online-users-list');
            if (users.length === 0) {
                listEl.innerHTML = '<div class="loading">No team members online</div>';
            } else {
                listEl.innerHTML = users.map(u => `
                    <div class="online-user">
                        <div class="online-status"></div>
                        <div class="online-user-info">
                            <div class="online-user-email">${escapeHtml(u.email)}</div>
                            <div class="online-user-page">${escapeHtml(u.page)}</div>
                        </div>
                    </div>
                `).join('');
            }
        })
        .catch(err => console.error('Online users error:', err));

    if (!onlineUsersInterval) {
        onlineUsersInterval = setInterval(updateOnlineUsers, 10000);
    }
}

// ========== REAL-TIME ALERTS (SSE) ==========

function startAlertStream() {
    if (eventSource) {
        eventSource.close();
    }

    eventSource = new EventSource('/api/alerts/stream');

    eventSource.onmessage = function (event) {
        try {
            const alert = JSON.parse(event.data);
            addAlertToTable(alert);
            showNotification(alert);
            updateStats();
        } catch (e) {
            console.error('Error parsing alert:', e);
        }
    };

    eventSource.onerror = function () {
        console.error('SSE connection error - reconnecting in 5s');
        eventSource.close();
        setTimeout(startAlertStream, 5000);
    };
}

function addAlertToTable(alert) {
    const table = document.getElementById('alerts-table');
    if (!table) return;

    const tbody = table.getElementsByTagName('tbody')[0];
    const row = tbody.insertRow(0);
    row.className = `alert-row alert-${alert.level}`;

    const levelBadge = alert.level === 'critical' ? '🔴' :
        alert.level === 'warning' ? '🟡' : '🔵';

    row.innerHTML = `
        <td class="timestamp">${formatTimestamp(alert.timestamp)}</td>
        <td><span class="badge badge-${alert.level}">${levelBadge} ${alert.level.toUpperCase()}</span></td>
        <td class="message">${escapeHtml(alert.message)}</td>
        <td class="process-name"><code>${escapeHtml(alert.process_name || 'N/A')}</code></td>
        <td><span class="badge badge-success">✅ STOPPED</span></td>
    `;

    row.style.animation = 'slideIn 0.5s';
}

function showNotification(alert) {
    if ('Notification' in window && Notification.permission === 'granted') {
        new Notification('🚨 SafeMode Alert', {
            body: alert.message,
            icon: '/static/favicon.ico'
        });
    }
}

function updateStats() {
    fetchstats('/api/stats')
        .then(r => r.json())
        .then(data => {
            document.querySelector('.stat-card-primary .stat-value').textContent = data.total_alerts;
            document.querySelector('.stat-card-danger .stat-value').textContent = data.critical_alerts;
            document.querySelector('.stat-card-success .stat-value').textContent = data.active_endpoints;
        })
        .catch(err => console.error('Stats error:', err));
}

// ========== UTILITIES ==========

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatTimestamp(isoString) {
    const date = new Date(isoString);
    return date.toLocaleString('en-GB', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
}

// Request notification permission
if ('Notification' in window && Notification.permission === 'default') {
    Notification.requestPermission();
}
