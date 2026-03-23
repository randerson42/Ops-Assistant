// LightWork Ops Agent — Frontend

const API = '';
let currentTeamId = null;
let currentCommitmentId = null;

// --- Navigation ---

function navigate(view) {
    document.querySelectorAll('[id^="view-"]').forEach(el => el.classList.add('hidden'));
    document.getElementById(`view-${view}`).classList.remove('hidden');
    document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));
    document.querySelector(`[data-nav="${view}"]`).classList.add('active');

    if (view === 'dashboard') {
        closeTeamDetail();
        loadTeams();
        loadAlerts();
    }
}

// --- Teams ---

async function loadTeams() {
    const res = await fetch(`${API}/api/teams`);
    const teams = await res.json();
    const grid = document.getElementById('teams-grid');

    if (teams.length === 0) {
        grid.innerHTML = `
            <div class="empty-state col-span-full">
                <svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
                <p class="font-medium text-gray-500">No teams yet</p>
                <p class="text-sm mt-1">Add a team to get started</p>
            </div>`;
        return;
    }

    grid.innerHTML = teams.map(t => `
        <div class="team-card" onclick="openTeam(${t.id}, '${escapeHtml(t.name)}')">
            <div class="flex items-center justify-between mb-3">
                <h3 class="font-semibold text-gray-900">${escapeHtml(t.name)}</h3>
                <span class="text-sm text-gray-400">${t.commitment_count} commitment${t.commitment_count !== 1 ? 's' : ''}</span>
            </div>
            <div class="flex gap-3 flex-wrap">
                ${t.on_track ? `<span class="stat-pill status-on_track"><span class="status-dot dot-on_track"></span>${t.on_track} on track</span>` : ''}
                ${t.at_risk ? `<span class="stat-pill status-at_risk"><span class="status-dot dot-at_risk"></span>${t.at_risk} at risk</span>` : ''}
                ${t.missed ? `<span class="stat-pill status-missed"><span class="status-dot dot-missed"></span>${t.missed} missed</span>` : ''}
                ${t.completed ? `<span class="stat-pill status-completed"><span class="status-dot dot-completed"></span>${t.completed} done</span>` : ''}
                ${t.commitment_count === 0 ? '<span class="text-sm text-gray-400">No commitments</span>' : ''}
            </div>
        </div>
    `).join('');
}

async function addTeam() {
    const name = document.getElementById('team-name-input').value.trim();
    if (!name) return;
    await fetch(`${API}/api/teams`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name }),
    });
    document.getElementById('team-name-input').value = '';
    closeModal();
    loadTeams();
}

function openTeam(teamId, teamName) {
    currentTeamId = teamId;
    document.getElementById('teams-grid').classList.add('hidden');
    document.querySelector('#view-dashboard > .flex').classList.add('hidden');
    document.getElementById('team-detail').classList.remove('hidden');
    document.getElementById('commitment-detail').classList.add('hidden');
    document.getElementById('team-detail-name').textContent = teamName;
    loadCommitments(teamId);
}

function closeTeamDetail() {
    currentTeamId = null;
    document.getElementById('teams-grid').classList.remove('hidden');
    document.querySelector('#view-dashboard > .flex').classList.remove('hidden');
    document.getElementById('team-detail').classList.add('hidden');
    document.getElementById('commitment-detail').classList.add('hidden');
}

// --- Commitments ---

async function loadCommitments(teamId) {
    const res = await fetch(`${API}/api/commitments?team_id=${teamId}`);
    const commitments = await res.json();
    const list = document.getElementById('commitments-list');

    if (commitments.length === 0) {
        list.innerHTML = `
            <div class="empty-state">
                <p class="font-medium text-gray-500">No commitments yet</p>
                <p class="text-sm mt-1">Add a commitment to start tracking</p>
            </div>`;
        return;
    }

    list.innerHTML = commitments.map(c => `
        <div class="commitment-row" onclick="openCommitment(${c.id})">
            <div class="flex items-center gap-3">
                <span class="status-dot dot-${c.status}"></span>
                <div>
                    <div class="font-medium text-gray-900">${escapeHtml(c.title)}</div>
                    <div class="text-sm text-gray-500">
                        ${c.owner ? escapeHtml(c.owner) + ' · ' : ''}
                        Due ${formatDate(c.deadline)}
                        ${c.days_remaining < 0 ? `<span class="text-red-500 font-medium">(${Math.abs(c.days_remaining)}d overdue)</span>` :
                          c.days_remaining <= 3 ? `<span class="text-amber-500 font-medium">(${c.days_remaining}d left)</span>` :
                          `(${c.days_remaining}d left)`}
                    </div>
                </div>
            </div>
            <div class="flex items-center gap-2">
                <span class="status-badge status-${c.status}">${formatStatus(c.status)}</span>
                <span class="text-xs text-gray-400">${c.update_count} update${c.update_count !== 1 ? 's' : ''}</span>
            </div>
        </div>
    `).join('');
}

async function addCommitment() {
    const title = document.getElementById('commitment-title-input').value.trim();
    const deadline = document.getElementById('commitment-deadline-input').value;
    if (!title || !deadline) return;

    await fetch(`${API}/api/commitments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            team_id: currentTeamId,
            title,
            description: document.getElementById('commitment-desc-input').value.trim() || null,
            owner: document.getElementById('commitment-owner-input').value.trim() || null,
            deadline,
        }),
    });
    closeModal();
    loadCommitments(currentTeamId);
}

async function openCommitment(commitmentId) {
    currentCommitmentId = commitmentId;
    const res = await fetch(`${API}/api/commitments/${commitmentId}`);
    const c = await res.json();

    document.getElementById('team-detail').classList.add('hidden');
    document.getElementById('commitment-detail').classList.remove('hidden');
    document.getElementById('commitment-detail-title').textContent = c.title;

    document.getElementById('commitment-info').innerHTML = `
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
            <div>
                <div class="text-xs text-gray-500 uppercase tracking-wide">Status</div>
                <div class="mt-1 flex items-center gap-2">
                    <span class="status-badge status-${c.status}">${formatStatus(c.status)}</span>
                    <button onclick="showModal('edit-status')" class="text-xs text-indigo-600 hover:underline">change</button>
                </div>
            </div>
            <div>
                <div class="text-xs text-gray-500 uppercase tracking-wide">Deadline</div>
                <div class="mt-1 font-medium">${formatDate(c.deadline)}</div>
            </div>
            <div>
                <div class="text-xs text-gray-500 uppercase tracking-wide">Owner</div>
                <div class="mt-1 font-medium">${c.owner || '—'}</div>
            </div>
            <div>
                <div class="text-xs text-gray-500 uppercase tracking-wide">Days Left</div>
                <div class="mt-1 font-medium ${c.days_remaining < 0 ? 'text-red-600' : c.days_remaining <= 3 ? 'text-amber-600' : ''}">${c.days_remaining < 0 ? Math.abs(c.days_remaining) + 'd overdue' : c.days_remaining + 'd'}</div>
            </div>
        </div>
        ${c.description ? `<p class="text-sm text-gray-600">${escapeHtml(c.description)}</p>` : ''}
        <div class="mt-4 flex gap-2">
            <button onclick="deleteCommitment(${c.id})" class="btn-danger">Delete commitment</button>
        </div>
    `;

    renderUpdates(c.updates || []);
}

function backToTeam() {
    document.getElementById('commitment-detail').classList.add('hidden');
    document.getElementById('team-detail').classList.remove('hidden');
    loadCommitments(currentTeamId);
}

async function updateStatus() {
    const status = document.getElementById('status-select').value;
    await fetch(`${API}/api/commitments/${currentCommitmentId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
    });
    closeModal();
    openCommitment(currentCommitmentId);
}

async function deleteCommitment(id) {
    if (!confirm('Delete this commitment?')) return;
    await fetch(`${API}/api/commitments/${id}`, { method: 'DELETE' });
    backToTeam();
}

// --- Updates ---

function renderUpdates(updates) {
    const timeline = document.getElementById('updates-timeline');
    if (updates.length === 0) {
        timeline.innerHTML = '<div class="empty-state"><p class="text-gray-500">No updates logged yet</p></div>';
        return;
    }
    timeline.innerHTML = `<div class="pl-5 border-l-2 border-gray-200 space-y-3">
        ${updates.map(u => `
            <div class="update-item">
                <div class="text-sm text-gray-900">${escapeHtml(u.content)}</div>
                <div class="text-xs text-gray-400 mt-2 flex gap-3">
                    <span>${formatDateTime(u.created_at)}</span>
                    ${u.author ? `<span>by ${escapeHtml(u.author)}</span>` : ''}
                    <span class="status-badge status-${u.source === 'email' ? 'at_risk' : 'on_track'}">${u.source}</span>
                </div>
            </div>
        `).join('')}
    </div>`;
}

async function addUpdate() {
    const content = document.getElementById('update-content-input').value.trim();
    if (!content) return;
    await fetch(`${API}/api/commitments/${currentCommitmentId}/updates`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            content,
            author: document.getElementById('update-author-input').value.trim() || null,
            source: 'manual',
        }),
    });
    document.getElementById('update-content-input').value = '';
    document.getElementById('update-author-input').value = '';
    closeModal();
    openCommitment(currentCommitmentId);
}

// --- Alerts ---

async function loadAlerts() {
    const res = await fetch(`${API}/api/alerts`);
    const alerts = await res.json();
    const banner = document.getElementById('alerts-banner');
    const list = document.getElementById('alerts-list');

    if (alerts.length === 0) {
        banner.classList.add('hidden');
        return;
    }

    banner.classList.remove('hidden');
    list.innerHTML = alerts.map(a =>
        `<div>• <strong>${escapeHtml(a.title)}</strong> (${escapeHtml(a.team)}): ${a.reasons.join(', ')}</div>`
    ).join('');
}

// --- Weekly Summary ---

async function generateSummary() {
    const btn = document.getElementById('btn-generate-summary');
    const content = document.getElementById('summary-content');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Generating...';
    content.innerHTML = '<div class="text-center py-8"><span class="spinner"></span><p class="text-sm text-gray-500 mt-3">Generating AI summary...</p></div>';

    try {
        const res = await fetch(`${API}/api/summary`);
        const data = await res.json();
        content.innerHTML = renderMarkdown(data.summary);
    } catch (e) {
        content.innerHTML = `<p class="text-red-500">Error generating summary: ${e.message}</p>`;
    }

    btn.disabled = false;
    btn.textContent = 'Generate Summary';
}

// --- Email Simulation ---

async function sendSimulatedEmail() {
    const btn = document.getElementById('btn-send-email');
    const resultDiv = document.getElementById('email-result');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Processing...';

    const payload = {
        from_address: document.getElementById('email-from').value.trim(),
        subject: document.getElementById('email-subject').value.trim(),
        body: document.getElementById('email-body').value.trim(),
    };

    if (!payload.from_address || !payload.subject || !payload.body) {
        resultDiv.classList.remove('hidden');
        resultDiv.className = 'mt-6 p-4 rounded-lg bg-red-50 border border-red-200 text-red-700';
        resultDiv.textContent = 'Please fill in all fields.';
        btn.disabled = false;
        btn.textContent = 'Send Email';
        return;
    }

    try {
        const res = await fetch(`${API}/api/email/inbound`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        const data = await res.json();
        resultDiv.classList.remove('hidden');

        if (data.matched) {
            resultDiv.className = 'mt-6 p-4 rounded-lg bg-green-50 border border-green-200';
            resultDiv.innerHTML = `
                <div class="font-medium text-green-800 mb-1">Matched to commitment</div>
                <div class="text-sm text-green-700">
                    <strong>${escapeHtml(data.commitment_title)}</strong><br>
                    Update logged: "${escapeHtml(data.update.content)}"
                </div>`;
        } else {
            resultDiv.className = 'mt-6 p-4 rounded-lg bg-amber-50 border border-amber-200';
            resultDiv.innerHTML = `
                <div class="font-medium text-amber-800 mb-1">No match found</div>
                <div class="text-sm text-amber-700">${escapeHtml(data.reason || 'Could not match to a commitment')}</div>
                ${data.parsed_update ? `<div class="text-sm text-amber-600 mt-1">Parsed: "${escapeHtml(data.parsed_update)}"</div>` : ''}`;
        }
    } catch (e) {
        resultDiv.classList.remove('hidden');
        resultDiv.className = 'mt-6 p-4 rounded-lg bg-red-50 border border-red-200 text-red-700';
        resultDiv.textContent = `Error: ${e.message}`;
    }

    btn.disabled = false;
    btn.textContent = 'Send Email';
}

// --- Modals ---

function showModal(type) {
    document.getElementById('modal-overlay').classList.remove('hidden');
    document.querySelectorAll('[id^="modal-"]').forEach(el => {
        if (el.id !== 'modal-overlay') el.classList.add('hidden');
    });
    document.getElementById(`modal-${type}`).classList.remove('hidden');
}

function closeModal() {
    document.getElementById('modal-overlay').classList.add('hidden');
}

document.getElementById('modal-overlay').addEventListener('click', (e) => {
    if (e.target === e.currentTarget) closeModal();
});

// --- Helpers ---

function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function formatDate(dateStr) {
    const d = new Date(dateStr + 'T00:00:00');
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

function formatDateTime(dtStr) {
    const d = new Date(dtStr);
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function formatStatus(status) {
    return status.replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase());
}

function renderMarkdown(text) {
    // Simple markdown renderer
    return text
        .replace(/^### (.*$)/gm, '<h3>$1</h3>')
        .replace(/^## (.*$)/gm, '<h2>$1</h2>')
        .replace(/^# (.*$)/gm, '<h1>$1</h1>')
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/^- (.*$)/gm, '<li>$1</li>')
        .replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>')
        .replace(/^---$/gm, '<hr>')
        .replace(/\n\n/g, '</p><p>')
        .replace(/\n/g, '<br>');
}

// --- Init ---

document.addEventListener('DOMContentLoaded', () => {
    loadTeams();
    loadAlerts();
});
