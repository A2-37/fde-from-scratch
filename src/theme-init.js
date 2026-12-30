// Applies the saved theme before first paint to avoid a flash. Loaded as a classic,
// render-blocking script from <head> so the Content-Security-Policy needs no inline script.
try {
  const theme = localStorage.getItem('fde_theme');
  if (theme) document.documentElement.dataset.theme = theme;
  // A saved theme overrides the system one, so give every theme-color tag its colour.
  if (theme === 'light' || theme === 'dark') {
    for (const meta of document.querySelectorAll('meta[name="theme-color"]')) meta.content = theme === 'light' ? '#F5F6F2' : '#0A0E14';
  }
} catch { /* storage unavailable */ }
