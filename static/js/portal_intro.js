(function () {
    'use strict';

    function setupPortalIntro() {
        var portal = document.querySelector('[data-portal-intro]');
        if (!portal || !document.documentElement.classList.contains('portal-intro-pending')) return;

        var word = portal.querySelector('.portal-intro-word');
        var tagline = portal.querySelector('.portal-intro-tagline');
        var cue = portal.querySelector('.portal-intro-cue');
        var mode = portal.getAttribute('data-portal-mode');
        var background = [];
        var entering = false;
        var finished = false;

        function restorePage() {
            background.forEach(function (item) {
                item.element.inert = item.wasInert;
            });
            document.body.classList.remove('portal-locked');
            document.documentElement.classList.remove('portal-intro-pending');
        }

        function finishIntro() {
            if (finished) return;
            finished = true;
            restorePage();
            portal.remove();

            if (mode === 'once-per-session') {
                try {
                    window.sessionStorage.setItem('herixPortalEntered', '1');
                } catch (error) {
                    console.warn('Portal intro session storage is unavailable.', error);
                }
            }

            var brand = document.querySelector('.heritage-navbar .navbar-brand');
            if (brand) {
                var clearProgrammaticFocus = function () {
                    brand.classList.remove('portal-intro--programmatic-focus');
                    document.removeEventListener('keydown', clearProgrammaticFocus);
                    document.removeEventListener('pointerdown', clearProgrammaticFocus);
                };
                brand.classList.add('portal-intro--programmatic-focus');
                document.addEventListener('keydown', clearProgrammaticFocus);
                document.addEventListener('pointerdown', clearProgrammaticFocus);
                brand.focus({ preventScroll: true });
            }
        }

        if (!window.gsap) {
            console.error('GSAP did not load; skipping the portal animation.');
            finishIntro();
            return;
        }

        Array.prototype.forEach.call(document.body.children, function (element) {
            if (element === portal || element.tagName === 'SCRIPT') return;
            background.push({ element: element, wasInert: element.inert });
            element.inert = true;
        });
        document.body.classList.add('portal-locked');
        portal.removeAttribute('aria-hidden');
        portal.classList.add('portal-intro--programmatic-focus');
        portal.addEventListener('keydown', function () {
            portal.classList.remove('portal-intro--programmatic-focus');
        }, { once: true });
        portal.addEventListener('pointerdown', function () {
            portal.classList.remove('portal-intro--programmatic-focus');
        }, { once: true });
        portal.focus({ preventScroll: true });

        portal.addEventListener('click', function () {
            if (entering) return;
            entering = true;
            portal.disabled = true;

            var timeline = window.gsap.timeline({ onComplete: finishIntro });
            timeline.to(word, {
                scale: 28,
                transformOrigin: '50% 50%',
                duration: 1.9,
                ease: 'expo.in',
                force3D: true
            }, 0);
            timeline.to(cue, {
                autoAlpha: 0,
                duration: 0.18,
                ease: 'power2.out'
            }, 0);
            timeline.to(tagline, {
                autoAlpha: 0,
                duration: 0.18,
                ease: 'power2.out'
            }, 0);
            timeline.to(portal, {
                autoAlpha: 0,
                duration: 0.25,
                ease: 'power1.out'
            }, 1.62);
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', setupPortalIntro, { once: true });
    } else {
        setupPortalIntro();
    }
})();
