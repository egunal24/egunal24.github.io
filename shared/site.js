// Shared by every page. Include it right after <body>:
//   <script src="shared/site.js"></script>   (with ../ as needed)
// It draws the navbar where the script tag is, and moves the background texture.

(() => {
  const script = document.currentScript;
  // The site root, worked out from this file's own address (shared/site.js -> ../),
  // so the links work on pages at any depth and on any host.
  const root = new URL('..', script.src).href;

  // ---------- Navbar ----------
  // To add a page to the menu, add a line here.
  const menu = [
    ['Home', ''],
    ['Blog', 'blog/'],
    ['Career', 'career/'],
    ['2027', '2027/'],
  ];

  script.insertAdjacentHTML('beforebegin', `
  <nav class="navbar bg-dark-subtle">
    <div class="container">
      <a class="navbar-brand d-flex align-items-center gap-2" href="${root}"><img src="${root}images/logo.jpg" alt="" width="38" height="38" class="rounded-circle"><span class="d-flex flex-column lh-1 gap-1">earthworld<span class="text-body-secondary" style="font-size: 0.875rem;">@egeunal.net</span></span></a>
      <div class="d-flex align-items-center gap-3">
        <a class="nav-link nav-icon" href="https://github.com/egunal24" target="_blank" rel="noopener" aria-label="GitHub"><i class="bi bi-github"></i></a>
        <a class="nav-link nav-icon" href="https://www.linkedin.com/in/ege-%C3%BCnal-80363729b/" target="_blank" rel="noopener" aria-label="LinkedIn"><i class="bi bi-linkedin"></i></a>
        <div class="dropdown">
          <button class="btn nav-icon border-0 px-1" type="button" data-bs-toggle="dropdown" aria-expanded="false" aria-label="Menu">
            <i class="bi bi-list"></i>
          </button>
          <ul class="dropdown-menu dropdown-menu-end">
            ${menu.map(([label, path]) => `<li><a class="dropdown-item" href="${root}${path}">${label}</a></li>`).join('\n            ')}
          </ul>
        </div>
      </div>
    </div>
  </nav>`);

  // ---------- Background texture ----------
  // Slide it diagonally (down and left) as the page scrolls down.
  const html = document.documentElement;
  const speed = 0.25;  // texture moves this many px per px scrolled
  const moveTexture = () => {
    html.style.setProperty('--topo-x', `${-scrollY * speed}px`);
    html.style.setProperty('--topo-y', `${scrollY * speed}px`);
  };
  addEventListener('scroll', moveTexture, { passive: true });
  moveTexture();  // in case the page opens already scrolled (e.g. after a reload)
})();
