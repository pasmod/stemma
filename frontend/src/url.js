export function normalizeSourceUrl(url) {
  if (!url) return '';
  const value = String(url).trim();
  if (!value) return '';

  const duplicatedGanjoor = 'https://ganjoor.net/https://ganjoor.net/';
  if (value.startsWith(duplicatedGanjoor)) {
    return `https://ganjoor.net/${value.slice(duplicatedGanjoor.length)}`;
  }

  if (/^https?:\/\//i.test(value)) return value;

  if (value.startsWith('/')) {
    return `https://ganjoor.net${value}`;
  }

  return `https://ganjoor.net/${value}`;
}
