document.addEventListener('DOMContentLoaded', () => {
    // Password visibility toggle buttons
    document.querySelectorAll('[data-toggle-password]').forEach((button) => {
        button.addEventListener('click', () => {
            const targetId = button.getAttribute('data-toggle-password');
            const input = document.getElementById(targetId);
            if (!input) {
                return;
            }
            const isHidden = input.type === 'password';
            input.type = isHidden ? 'text' : 'password';
            button.textContent = isHidden ? 'Hide' : 'Show';
        });
    });

    // Live password match hint on signup form
    const passwordInput = document.getElementById('id_password');
    const confirmInput = document.getElementById('id_confirm_password');
    const feedback = document.getElementById('password-match-feedback');

    if (passwordInput && confirmInput && feedback) {
        const updateMatchFeedback = () => {
            if (!confirmInput.value) {
                feedback.textContent = '';
                feedback.className = 'small mt-1';
                return;
            }
            if (passwordInput.value === confirmInput.value) {
                feedback.textContent = 'Passwords match.';
                feedback.className = 'small mt-1 text-success';
            } else {
                feedback.textContent = 'Passwords do not match.';
                feedback.className = 'small mt-1 text-danger';
            }
        };

        passwordInput.addEventListener('input', updateMatchFeedback);
        confirmInput.addEventListener('input', updateMatchFeedback);
    }
});
