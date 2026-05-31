import { Link } from 'react-router-dom';

// Hierarchy: this is stemma, a product. The publication is a small
// attribution above the product name. The product itself ("واژه‌سازی")
// is the primary mark.

export default function Header() {
  return (
    <header className="site-header">
      <div className="site-header__inner">
        <Link to="/" className="site-header__brand" aria-label="صفحه اصلی">
          <h1 className="site-header__product">واژه‌سازی</h1>
          <p className="site-header__tagline">
            ابزار پژوهش ریخت‌شناسی فارسی
          </p>
        </Link>

        <a
          className="site-header__action site-header__action--end"
          href="https://www.instagram.com/mosaic.magazine.official"
          target="_blank"
          rel="noreferrer"
          aria-label="اینستاگرام موزائیک"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <rect x="3" y="3" width="18" height="18" rx="5" />
            <circle cx="12" cy="12" r="4" />
            <circle cx="17.5" cy="6.5" r="0.6" fill="currentColor" stroke="none" />
          </svg>
        </a>
      </div>
    </header>
  );
}
