document.addEventListener('DOMContentLoaded', () => {
    // 1. Redirect Logic (Original functionality preserved for external links)
    const MAIN_APP_URL = 'http://localhost:3000';
    const loader = document.getElementById('loader-overlay');
    const loaderText = document.getElementById('loader-text');

    const initiateRedirect = (loadingMessage) => {
        loaderText.innerText = loadingMessage || 'Connecting to Gen-AI backend...';
        loader.classList.remove('hidden');
        setTimeout(() => {
            window.location.href = MAIN_APP_URL;
        }, 1500);
    };

    const redirectBtn = document.getElementById('main-redirect-btn');
    if(redirectBtn) redirectBtn.addEventListener('click', () => initiateRedirect('Opening main application...'));

    const pipelineForm = document.getElementById('pipeline-form');
    if(pipelineForm) pipelineForm.addEventListener('submit', (e) => {
        e.preventDefault();
        initiateRedirect('Initializing pipeline & redirecting to main application...');
    });

    const actionButtons = document.querySelectorAll('.action-redirect');
    actionButtons.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            initiateRedirect(`Executing "${btn.innerText.trim()}" in main application...`);
        });
    });

    // 2. Funnel bars animation
    const barFills = document.querySelectorAll('.bar-fill');
    barFills.forEach(bar => {
        const targetWidth = bar.style.width;
        bar.style.width = '0%';
        setTimeout(() => {
            bar.style.transition = 'width 1.5s cubic-bezier(0.22, 1, 0.36, 1)';
            bar.style.width = targetWidth;
        }, 300);
    });

    // --- NEW LOGIC FOR DYNAMIC SIDEBAR AND API FETCHING ---
    const API_BASE = 'http://localhost:5000/api';
    
    // Tab Switching
    const navLinks = document.querySelectorAll('.nav-links a[data-view]');
    const views = document.querySelectorAll('.view-section');

    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            
            // Remove active from all links and views
            navLinks.forEach(n => n.classList.remove('active'));
            views.forEach(v => v.classList.remove('active'));
            
            // Add active to current
            link.classList.add('active');
            const targetView = link.getAttribute('data-view');
            document.getElementById(targetView).classList.add('active');
            
            // Trigger specific rendering based on view
            if(targetView === 'view-dashboard') fetchDashboardStats();
            if(targetView === 'view-candidates') fetchCandidates();
            if(targetView === 'view-calendar') fetchInterviews();
            if(targetView === 'view-analytics') fetchAnalytics();
        });
    });

    // Fetch and populate functions
    async function fetchDashboardStats() {
        try {
            const res = await fetch(`${API_BASE}/agent0/status`);
            const data = await res.json();
            
            // Update stats dynamically
            const activePipelines = Object.keys(data).filter(k => data[k].exists).length;
            document.getElementById('stat-pipelines').innerText = activePipelines * 3; // Mock multiplier for visual
            document.getElementById('stat-candidates').innerText = data.resume_db?.screened_resumes || 0;
            document.getElementById('stat-interviews').innerText = data.responder_db?.total_responders || 0;
        } catch (err) {
            console.error('Failed to fetch stats:', err);
        }
    }

    async function fetchCandidates() {
        try {
            const res = await fetch(`${API_BASE}/db/candidate?limit=20`);
            const json = await res.json();
            const data = json.data;
            const tbody = document.querySelector('#candidates-table tbody');
            tbody.innerHTML = '';
            
            if (!data || data.length === 0) {
                tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; color: var(--text-muted);">No candidates sourced yet.</td></tr>';
                return;
            }
            
            data.forEach(item => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td><strong>${item.name || 'N/A'}</strong></td>
                    <td>${item.email || 'N/A'}</td>
                    <td>${item.role || 'N/A'}</td>
                    <td><span class="status-badge success">Sourced</span></td>
                `;
                tbody.appendChild(tr);
            });
        } catch (err) {
            console.error(err);
            document.querySelector('#candidates-table tbody').innerHTML = '<tr><td colspan="4" style="text-align: center; color: red;">Error loading candidates! Make sure backend is running.</td></tr>';
        }
    }

    async function fetchInterviews() {
        try {
            const res = await fetch(`${API_BASE}/db/responder?limit=20`);
            const json = await res.json();
            const data = json.data;
            const tbody = document.querySelector('#interviews-table tbody');
            tbody.innerHTML = '';
            
            if (!data || data.length === 0) {
                tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; color: var(--text-muted);">No interview responders yet.</td></tr>';
                return;
            }
            
            data.forEach(item => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td><strong>${item.name || 'N/A'}</strong></td>
                    <td>${item.email || 'N/A'}</td>
                    <td>${item.language || 'N/A'}</td>
                    <td><span style="font-family: monospace; font-size: 11px;">${item.token || 'N/A'}</span></td>
                `;
                tbody.appendChild(tr);
            });
        } catch (err) {
            console.error(err);
            document.querySelector('#interviews-table tbody').innerHTML = '<tr><td colspan="4" style="text-align: center; color: red;">Error loading interviews!</td></tr>';
        }
    }

    async function fetchAnalytics() {
        try {
            const res = await fetch(`${API_BASE}/db/master?limit=30`);
            const json = await res.json();
            const data = json.data;
            const tbody = document.querySelector('#analytics-table tbody');
            tbody.innerHTML = '';
            
            if (!data || data.length === 0) {
                tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; color: var(--text-muted);">No logs available.</td></tr>';
                return;
            }
            
            data.forEach(item => {
                const tr = document.createElement('tr');
                const time = item.timestamp ? new Date(item.timestamp).toLocaleString() : 'N/A';
                tr.innerHTML = `
                    <td style="font-size: 12px; color: var(--text-muted);">${time}</td>
                    <td><span style="font-family: monospace; font-size: 12px; color: #8b5cf6;">${item.session_id ? item.session_id.substring(0,8) + '...' : 'N/A'}</span></td>
                    <td><span class="status-badge info">${item.agent_name || 'System'}</span></td>
                    <td style="max-width: 300px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${item.log_msg || 'N/A'}</td>
                `;
                tbody.appendChild(tr);
            });
        } catch (err) {
            console.error(err);
            document.querySelector('#analytics-table tbody').innerHTML = '<tr><td colspan="4" style="text-align: center; color: red;">Error loading analytics!</td></tr>';
        }
    }

    // Initial fetch for Dashboard
    fetchDashboardStats();
});
