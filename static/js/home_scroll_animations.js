(function () {
    'use strict';

    var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion) return;
    if (!window.gsap) {
        console.error('GSAP did not load; skipping homepage scroll animations.');
        return;
    }

    var gsap = window.gsap;

    function observeOnce(elements, callback, options) {
        if (!('IntersectionObserver' in window)) {
            elements.forEach(callback);
            return;
        }

        var observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) return;
                observer.unobserve(entry.target);
                callback(entry.target);
            });
        }, options);
        elements.forEach(function (element) { observer.observe(element); });
    }

    function createSvgElement(tagName) {
        return document.createElementNS('http://www.w3.org/2000/svg', tagName);
    }

    function setupRangoliBloom() {
        var headings = document.querySelectorAll('.section-title');
        var petalPath = 'M24 5 C17 11 17 17 24 22 C31 17 31 11 24 5 Z';
        observeOnce(headings, function (heading) {
            var headingBounds = heading.getBoundingClientRect();
            var textRange = document.createRange();
            textRange.selectNodeContents(heading);
            var textRects = textRange.getClientRects();
            var textBounds = textRects[0];
            for (var rectIndex = 1; rectIndex < textRects.length; rectIndex += 1) {
                if (textRects[rectIndex].width > textBounds.width) textBounds = textRects[rectIndex];
            }

            var ornament = document.createElement('span');
            ornament.className = 'rangoli-bloom';
            ornament.setAttribute('aria-hidden', 'true');
            var ornamentSize = 22;
            var ornamentLeft = textBounds.right - headingBounds.left + 7;
            if (ornamentLeft + ornamentSize > headingBounds.width) {
                ornamentLeft = Math.max(0, textBounds.left - headingBounds.left - ornamentSize - 7);
            }
            ornament.style.left = ornamentLeft + 'px';
            ornament.style.top = (textBounds.top - headingBounds.top + textBounds.height / 2) + 'px';

            var svg = createSvgElement('svg');
            svg.setAttribute('viewBox', '0 0 48 48');
            svg.setAttribute('focusable', 'false');
            var group = createSvgElement('g');
            var paths = [];

            for (var index = 0; index < 8; index += 1) {
                var petal = createSvgElement('path');
                petal.setAttribute('d', petalPath);
                petal.setAttribute('transform', 'rotate(' + (index * 45) + ' 24 24)');
                group.appendChild(petal);
                paths.push(petal);
            }

            var center = createSvgElement('path');
            center.setAttribute('d', 'M24 21 A3 3 0 1 1 24 27 A3 3 0 1 1 24 21');
            group.appendChild(center);
            paths.push(center);
            svg.appendChild(group);
            ornament.appendChild(svg);
            heading.appendChild(ornament);

            paths.forEach(function (path) {
                var length = path.getTotalLength();
                gsap.set(path, { strokeDasharray: length, strokeDashoffset: length });
            });

            var timeline = gsap.timeline();
            timeline.fromTo(svg, {
                autoAlpha: 0,
                scale: 0.65,
                rotation: -22
            }, {
                autoAlpha: 0.72,
                scale: 1,
                rotation: 0,
                duration: 0.9,
                ease: 'back.out(1.5)'
            }, 0);
            timeline.to(paths, {
                strokeDashoffset: 0,
                duration: 0.72,
                stagger: 0.045,
                ease: 'power1.out'
            }, 0.08);
            timeline.set(paths, { clearProps: 'strokeDasharray,strokeDashoffset' });
        }, { threshold: 0.25, rootMargin: '0px 0px -12% 0px' });
    }

    function setupMapReveal() {
        var maps = document.querySelectorAll('[data-india-map] .india-map');
        observeOnce(maps, function (map) {
            var borders = map.querySelector('.map-borders');
            if (!borders) return;

            var length = borders.getTotalLength();
            if (!length) return;
            gsap.fromTo(borders, {
                stroke: '#e8892e',
                strokeDasharray: length,
                strokeDashoffset: length
            }, {
                stroke: '#fff',
                strokeDashoffset: 0,
                duration: 1.7,
                ease: 'power2.out',
                clearProps: 'strokeDasharray,strokeDashoffset'
            });
        }, { threshold: 0.18, rootMargin: '0px 0px -5% 0px' });
    }

    function setupOffscreenAnimations() {
        if (!('IntersectionObserver' in window)) return;

        var sections = document.querySelectorAll('.heritage-ticker, .hero, .stats-band, .cta');
        var observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                entry.target.classList.toggle('scroll-animations-paused', !entry.isIntersecting);
            });
        }, { rootMargin: '120px 0px' });
        sections.forEach(function (section) { observer.observe(section); });
    }

    function setupScrollTrail() {
        var trail = document.querySelector('[data-home-scroll-trail]');
        if (!trail) return;

        var fill = trail.querySelector('[data-scroll-trail-fill]');
        var markers = trail.querySelector('[data-scroll-trail-markers]');
        var chapters = document.querySelectorAll('[data-scroll-chapter]');
        var iconPaths = {
            lotus: [
                'M12 3 C9 7 9 10 12 13 C15 10 15 7 12 3 Z',
                'M12 13 C9 10 6 10 4 12 C5 15 8 16 12 15 C16 16 19 15 20 12 C18 10 15 10 12 13 Z',
                'M5 19 H19'
            ],
            arch: [
                'M4 20 H20',
                'M6 20 V10 A6 6 0 0 1 18 10 V20',
                'M9 20 V15 A3 3 0 0 1 15 15 V20'
            ],
            diya: [
                'M4 14 C6 18 18 18 20 14',
                'M4 14 H20',
                'M12 3 C10 6 10 8 12 10 C14 8 14 6 12 3 Z',
                'M6 20 H18'
            ]
        };
        var markerData = [];
        var framePending = false;
        var setProgress = gsap.quickSetter(fill, 'scaleY');

        chapters.forEach(function (chapter) {
            var marker = document.createElement('span');
            marker.className = 'home-scroll-trail-marker';
            marker.setAttribute('aria-hidden', 'true');
            var iconName = chapter.getAttribute('data-scroll-chapter');
            if (!iconPaths[iconName]) iconName = 'lotus';
            marker.setAttribute('data-icon', iconName);
            var icon = createSvgElement('svg');
            icon.setAttribute('viewBox', '0 0 24 24');
            icon.setAttribute('focusable', 'false');
            iconPaths[iconName].forEach(function (pathData) {
                var path = createSvgElement('path');
                path.setAttribute('d', pathData);
                icon.appendChild(path);
            });
            marker.appendChild(icon);
            markers.appendChild(marker);
            markerData.push({ chapter: chapter, marker: marker, progress: 0 });
        });

        function documentHeight() {
            return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
        }

        function updateLayout() {
            var maxScroll = Math.max(1, documentHeight() - window.innerHeight);
            markerData.forEach(function (item) {
                var top = item.chapter.getBoundingClientRect().top + (window.scrollY || window.pageYOffset);
                item.progress = Math.max(0, Math.min(1, (top - window.innerHeight * 0.35) / maxScroll));
                item.marker.style.top = (item.progress * 100) + '%';
            });
            updateProgress();
        }

        function updateProgress() {
            framePending = false;
            var maxScroll = Math.max(1, documentHeight() - window.innerHeight);
            var progress = Math.max(0, Math.min(1, (window.scrollY || window.pageYOffset) / maxScroll));
            setProgress(progress);
            markerData.forEach(function (item) {
                item.marker.classList.toggle('is-passed', progress >= item.progress);
            });
        }

        function scheduleUpdate() {
            if (framePending) return;
            framePending = true;
            window.requestAnimationFrame(updateProgress);
        }

        window.addEventListener('scroll', scheduleUpdate, { passive: true });
        window.addEventListener('resize', updateLayout);
        window.addEventListener('load', updateLayout, { once: true });
        updateLayout();

        if ('ResizeObserver' in window) {
            var resizeObserver = new ResizeObserver(updateLayout);
            resizeObserver.observe(document.documentElement);
        }
    }

    function initialize() {
        setupOffscreenAnimations();
        setupRangoliBloom();
        setupMapReveal();
        setupScrollTrail();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initialize, { once: true });
    } else {
        initialize();
    }
})();
