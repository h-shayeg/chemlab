export const fa = {
  appName: "ChemLab",
  common: {
    retry: "تلاش دوباره",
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
  notFound: {
    title: "صفحه پیدا نشد",
  },
} as const;
