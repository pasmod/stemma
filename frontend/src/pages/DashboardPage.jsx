import ModuleCard from '../components/ModuleCard.jsx';

const MODULES = [
  // Active modules — surfaced first.
  {
    title: 'استخراج بن',
    description: 'استخراج بن یک و بن دو از یک مصدر.',
    to: '/stems',
    status: 'pending',
  },
  {
    title: 'پیکره سیستم',
    description: 'مشاهدهٔ داده‌های موجود در پیکره.',
    to: '/corpus',
    status: 'in-development',
  },
  {
    title: 'دستورهای موجود',
    description: 'مشاهدهٔ دستورهای ذخیره‌شده در سیستم.',
    to: '/rules',
    status: 'pending',
  },
  // Disabled / coming-soon modules — pushed to the bottom.
  {
    title: 'جستجوی پیکره',
    description: 'جستجوی پیکره بر اساس تک واژه‌ها و ...',
    to: '/search',
    status: 'in-development',
    disabled: true,
  },
  {
    title: 'ساخت واژه از بن',
    description: 'قواعد مشتق‌سازی کاظم — به‌زودی',
    to: '#',
    status: 'coming-soon',
    disabled: true,
  },
];

export default function DashboardPage() {
  const active   = MODULES.filter(m => !m.disabled);
  const inactive = MODULES.filter(m =>  m.disabled);
  return (
    <main className="dashboard" dir="rtl">
      <div className="dashboard__intro">
        <h1 className="dashboard__title">ماژول‌های واژه‌سازی</h1>
        <p className="dashboard__lede">
          یک ماژول را انتخاب کنید تا وارد آن شوید.
        </p>
      </div>
      <div className="module-grid">
        {active.map(m => <ModuleCard key={m.title} {...m} />)}
      </div>
      {inactive.length > 0 && (
        <>
          <h2 className="dashboard__group">به‌زودی / در حال توسعه</h2>
          <div className="module-grid module-grid--muted">
            {inactive.map(m => <ModuleCard key={m.title} {...m} />)}
          </div>
        </>
      )}
    </main>
  );
}
