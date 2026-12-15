export const fa = {
  appName: "ChemLab",
  common: {
    retry: "تلاش دوباره",
    save: "ذخیره",
    saving: "در حال ثبت...",
    saveFailed: "ذخیره نشد. دوباره تلاش کنید.",
    edit: "ویرایش",
    loadMore: "بیشتر",
  },
  outside: {
    title: "فقط داخل تلگرام",
    body: "این برنامه فقط داخل تلگرام کار می‌کند. آن را از ربات ChemLab باز کنید.",
  },
  session: {
    error: "ارتباط با سرور برقرار نشد.",
  },
  gate: {
    title: "عضویت در کانال",
    body: "برای استفاده از ChemLab باید عضو کانال ما باشید.",
    openChannel: "باز کردن کانال",
    joined: "عضو شدم",
    notYet: "هنوز عضو کانال نشده‌اید.",
  },
  home: {
    title: "پروژه‌ها",
    empty: "هنوز پروژه‌ای نیست",
    greeting: (name: string) => `سلام ${name}`,
  },
  projects: {
    new: "پروژه جدید",
    active: "فعال",
    archivedTab: "بایگانی",
    archived: "بایگانی‌شده",
    title: "عنوان",
    description: "توضیحات",
    titleRequired: "عنوان را وارد کنید.",
    archive: "بایگانی پروژه",
    unarchive: "بازگرداندن از بایگانی",
    delete: "حذف پروژه",
    confirmArchive: "این پروژه بایگانی شود؟",
    confirmDelete: "این پروژه حذف شود؟",
    notFound: "پروژه پیدا نشد.",
  },
  samples: {
    title: "نمونه‌ها",
    comingSoon: "فهرست نمونه‌ها به‌زودی.",
  },
  notFound: {
    title: "صفحه پیدا نشد",
  },
} as const;
