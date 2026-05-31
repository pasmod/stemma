import { Link } from 'react-router-dom';

const STATUS_LABELS = {
  verified:        { label: 'تأیید شده', cls: 'verified' },
  experimental:    { label: 'آزمایشی',  cls: 'experimental' },
  pending:         { label: 'در انتظار تأیید کاظم', cls: 'experimental' },
  'in-development':{ label: 'در حال توسعه', cls: 'experimental' },
  'coming-soon':   { label: 'به‌زودی',  cls: 'coming-soon' },
};

export default function ModuleCard({ title, description, to, status, disabled }) {
  const badge = STATUS_LABELS[status];
  const body = (
    <>
      <div className="module-card__head">
        <h2 className="module-card__title">{title}</h2>
        {badge && (
          <span className={`module-card__badge module-card__badge--${badge.cls}`}>
            {badge.label}
          </span>
        )}
      </div>
      <p className="module-card__desc">{description}</p>
      <span className="module-card__cta">
        {disabled ? 'به‌زودی' : 'ورود ←'}
      </span>
    </>
  );

  if (disabled) {
    return <article className="module-card module-card--disabled" dir="rtl">{body}</article>;
  }
  return (
    <Link to={to} className="module-card" dir="rtl">
      {body}
    </Link>
  );
}
