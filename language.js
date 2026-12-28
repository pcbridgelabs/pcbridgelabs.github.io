(() => {
  const picker = document.querySelector('#language');
  const languages = Array.from(picker.options, option => option.value);
  const key = 'pcbridge.language';
  function match(tag) {
    const parts = tag.toLowerCase().replaceAll('_', '-').split('-');
    if (parts[0] === 'zh') {
      if (parts.includes('hans')) return 'zh-Hans';
      return parts.some(p => ['hant', 'tw', 'hk', 'mo'].includes(p)) ? 'zh-Hant' : 'zh-Hans';
    }
    const base = parts[0] === 'in' ? 'id' : parts[0];
    return languages.includes(base) ? base : null;
  }
  function url(tag) {
    const prefix = document.documentElement.dataset.root;
    return prefix + tag + '/index.html' + location.search + location.hash;
  }
  // Explicit locale URLs always win, including when shared from another device.
  if (document.documentElement.dataset.root === './') {
    let saved;
    try { saved = localStorage.getItem(key); } catch {}
    const tag = languages.includes(saved) ? saved :
      (navigator.languages || [navigator.language]).map(match).find(Boolean) || 'en';
    if (tag !== 'en') location.replace(url(tag));
  }
  picker.addEventListener('change', () => {
    if (!languages.includes(picker.value)) return;
    try { localStorage.setItem(key, picker.value); } catch {}
    location.assign(url(picker.value));
  });
  window.addEventListener('pageshow', () => { picker.value = document.documentElement.lang; });
})();
