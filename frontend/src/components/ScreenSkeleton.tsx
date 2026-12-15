export function ScreenSkeleton() {
  return (
    <div aria-busy="true" className="space-y-4 px-4 py-6">
      <div className="h-7 w-40 animate-pulse rounded-lg bg-secondary-bg" />
      <div className="h-24 w-full animate-pulse rounded-xl bg-secondary-bg" />
      <div className="h-24 w-full animate-pulse rounded-xl bg-secondary-bg" />
    </div>
  );
}
