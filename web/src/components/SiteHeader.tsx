import Link from "next/link";
import { Icon } from "./Icon";

type SiteHeaderProps = {
  stepLabel?: string;
  locality?: string | null;
  showBack?: boolean;
  showEdit?: boolean;
};

export function SiteHeader({
  stepLabel,
  locality,
  showBack,
  showEdit,
}: SiteHeaderProps) {
  return (
    <header className="sticky top-0 z-20 border-b border-light-outline-variant bg-light-surface-container-lowest">
      <div className="mx-auto flex h-16 max-w-[1200px] items-center justify-between gap-gutter-md px-gutter-lg">
        <div className="flex items-center gap-gutter-md">
          {showBack ? (
            <Link
              href="/preferences"
              aria-label="Back to preferences"
              className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-light-outline-variant bg-light-surface-container-lowest text-light-on-surface hover:bg-light-surface-container-low"
            >
              <Icon name="arrow_back" className="text-[20px]" />
            </Link>
          ) : null}

          <div className="flex items-center gap-gutter-sm">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-light-primary text-light-on-primary">
              <Icon name="restaurant" className="text-[22px]" />
            </span>
            <Link
              href="/preferences"
              className="font-headline text-title-lg text-light-on-surface"
            >
              ZestTable
            </Link>
          </div>

          {locality ? (
            <>
              <span className="text-light-outline-variant">|</span>
              <div className="flex items-center gap-1.5 text-light-on-surface">
                <Icon
                  name="location_on"
                  className="text-[18px] text-light-primary"
                />
                <span className="font-body text-label-lg">
                  {locality}, Bengaluru
                </span>
              </div>
            </>
          ) : null}
        </div>

        <div className="flex items-center gap-gutter-md">
          {stepLabel ? (
            <span className="rounded-full bg-light-surface-container px-3 py-1 font-body text-label-sm text-light-primary">
              {stepLabel}
            </span>
          ) : null}
          {showEdit ? (
            <Link
              href="/preferences"
              className="inline-flex items-center gap-gutter-sm rounded-md border border-light-outline-variant bg-light-surface-container-low px-gutter-md py-2 font-body text-label-lg text-light-primary hover:bg-light-surface-container"
            >
              <Icon name="tune" className="text-[18px]" />
              Edit preferences
            </Link>
          ) : null}
        </div>
      </div>
    </header>
  );
}
