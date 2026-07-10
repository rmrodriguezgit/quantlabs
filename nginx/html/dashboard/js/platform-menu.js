(function(){
  const bootTheme = () => {
    const script = document.createElement('script');
    script.src = '/dashboard/js/theme.js?v=20260614-quantlabs-shell';
    script.onload = () => window.dispatchEvent(new Event('quantlabs-theme-ready'));
    document.head.appendChild(script);
  };
  if (!window.QuantLabsTheme) bootTheme();

  const aside = document.querySelector('aside:not(.sidebar):not(.side-panel):not(#sidePanel)');
  if (!aside) return;

  const normalize = (path) => path.replace(/\/+$/, '/') || '/';
  const current = normalize(window.location.pathname);
  const isActive = (href) => {
    if (href === '/dashboard/') return current === '/dashboard/';
    if (href === '/dashboard/harness/') return current === '/dashboard/harness/';
    if (href === '/auth/me') return window.location.pathname === '/auth/me';
    if (href === '/') return window.location.pathname === '/';
    return current.startsWith(href);
  };
  const item = ({ href, icon, label, target, danger }) => {
    const active = isActive(href) ? ' active' : '';
    const dangerStyle = danger ? ' style="margin-top:auto;color:var(--ql-danger);"' : '';
    const targetAttr = target ? ` target="${target}" rel="noopener"` : '';
    return `<a href="${href}" class="nav-link${active}"${targetAttr}${dangerStyle}><span class="nav-icon">${icon}</span><span>${label}</span></a>`;
  };

  const platform = [
    { href: '/dashboard/', icon: 'DB', label: 'Command Center' },
    { href: '/dashboard/polymarket/', icon: 'PM', label: 'Polymarket Live' },
    { href: '/dashboard/validation/', icon: 'VA', label: 'Validation' },
    { href: '/dashboard/harness/', icon: 'AH', label: 'Agent Harness' },
    { href: '/dashboard/harness/loops/', icon: 'LP', label: 'AI Loops' },
    { href: '/dashboard/agents/', icon: 'AG', label: 'Agent Catalog' },
    { href: '/dashboard/mcp-harness/', icon: 'MH', label: 'MCP Harness' },
    { href: '/dashboard/mcp-ocean/', icon: 'MO', label: 'MCP OCEAN' },
    { href: '/dashboard/mcp-buho/', icon: 'MB', label: 'MCP BUHO' },
    { href: '/dashboard/mcp-escola/', icon: 'ME', label: 'MCP ESCOLA' },
    { href: '/dashboard/mcp-ibero/', icon: 'MI', label: 'MCP IBERO' },
    { href: '/dashboard/harness-casaos/', icon: 'OS', label: 'Harness CasaOS' },
    { href: '/dashboard/ocean/', icon: 'OC', label: 'OCEAN' },
    { href: '/dashboard/buho/', icon: 'BH', label: 'BUHO Legal' },
    { href: '/dashboard/documents/', icon: 'DC', label: 'Documents' },
    { href: '/dashboard/escola/', icon: 'ES', label: 'ESCOLA' },
    { href: '/dashboard/ecc/', icon: 'ECC', label: 'ECC' },
    { href: '/dashboard/api/', icon: 'API', label: 'API QuantLab' },
    { href: '/llm/', icon: 'LLM', label: 'LLM Local' },
    { href: '/research/', icon: 'RS', label: 'Research Notebook' },
    { href: '/ops/', icon: 'OS', label: 'CasaOS Ops' },
    { href: '/dashboard/bitaxe/', icon: 'BX', label: 'BitAxe Miner' },
    { href: '/jupyter/', icon: 'JP', label: 'Jupyter Diario', target: '_blank' },
    { href: '/jupyter-gpu/', icon: 'GPU', label: 'Jupyter GPU', target: '_blank' }
  ];
  const account = [
    { href: '/auth/me', icon: 'ME', label: 'Mi cuenta' },
    { href: '/', icon: 'QL', label: 'Landing' },
    { href: '/logout', icon: 'OUT', label: 'Logout', danger: true }
  ];

  const render = (adminItems = []) => {
    aside.innerHTML = [
      '<div class="nav-label">QuantLabs Platform</div>',
      ...platform.map(item),
      '<div class="nav-divider"></div>',
      '<div class="nav-label">Vista</div>',
      '<div id="themeSlot"></div>',
      '<div class="nav-divider"></div>',
      '<div class="nav-label">Cuenta</div>',
      ...adminItems.map(item),
      ...account.map(item)
    ].join('');
    const slot = document.getElementById('themeSlot');
    const mount = () => {
      if (!slot || !window.QuantLabsTheme) return;
      slot.innerHTML = '';
      slot.appendChild(window.QuantLabsTheme.button());
      window.QuantLabsTheme.apply(window.QuantLabsTheme.current());
    };
    mount();
    if (slot && !window.QuantLabsTheme) window.addEventListener('quantlabs-theme-ready', mount, { once: true });
  };

  render();
  fetch('/auth/userinfo', { credentials: 'same-origin', cache: 'no-store' })
    .then((r) => r.ok ? r.json() : null)
    .then((data) => {
      if (data && data.role === 'admin') render([
        { href: '/dashboard/system/', icon: 'SYS', label: 'Infra / UPS' },
        { href: '/admin/users', icon: 'USR', label: 'Usuarios' }
      ]);
    })
    .catch(() => {});
})();
