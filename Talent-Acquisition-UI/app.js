document.addEventListener('DOMContentLoaded', () => {
    // 1. Counter Animation for stats
    const counters = document.querySelectorAll('.counter');
    const speed = 200; // The lower the slower

    counters.forEach(counter => {
        const updateCount = () => {
            const target = +counter.getAttribute('data-target');
            const count = +counter.innerText;

            // Lower inc to slow and higher to fast
            const inc = target / speed;

            // Check if target is reached
            if (count < target) {
                // Add inc to count and output in counter
                counter.innerText = Math.ceil(count + inc);
                // Call function every ms
                setTimeout(updateCount, 15);
            } else {
                counter.innerText = target;
            }
        };

        // Delay start slightly for effect
        setTimeout(updateCount, 500);
    });

    // 2. Redirect Logic
    const MAIN_APP_URL = 'http://localhost:3000';
    const loader = document.getElementById('loader-overlay');
    const loaderText = document.getElementById('loader-text');

    const initiateRedirect = (loadingMessage) => {
        loaderText.innerText = loadingMessage || 'Connecting to Gen-AI backend...';
        loader.classList.remove('hidden');
        
        // Simulate processing time then redirect
        setTimeout(() => {
            window.location.href = MAIN_APP_URL;
        }, 1500);
    };

    // Sidebar button redirect
    document.getElementById('main-redirect-btn').addEventListener('click', () => {
        initiateRedirect('Opening main application...');
    });

    // Pipeline Form Submit redirect
    document.getElementById('pipeline-form').addEventListener('submit', (e) => {
        e.preventDefault();
        initiateRedirect('Initializing pipeline & redirecting to main application...');
    });

    // Intercative Module Buttons redirect
    const actionButtons = document.querySelectorAll('.action-redirect');
    actionButtons.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const actionText = btn.innerText.trim();
            initiateRedirect(`Executing "${actionText}" in main application...`);
        });
    });

    // 3. Funnel bars animation on load
    const barFills = document.querySelectorAll('.bar-fill');
    barFills.forEach(bar => {
        const targetWidth = bar.style.width;
        bar.style.width = '0%';
        setTimeout(() => {
            bar.style.transition = 'width 1.5s cubic-bezier(0.22, 1, 0.36, 1)';
            bar.style.width = targetWidth;
        }, 300);
    });
});
