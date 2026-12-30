"use client";

import { useEffect, useState } from "react";
import { Icon } from "./Icon";
import type { RankedRecommendation } from "@/lib/types";

const FALLBACK_IMAGE =
  "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=900&h=600&q=80";

type RestaurantCardProps = {
  item: RankedRecommendation;
  diningLabel: string;
  imageUrl: string;
};

export function RestaurantCard({
  item,
  diningLabel,
  imageUrl,
}: RestaurantCardProps) {
  const [src, setSrc] = useState(imageUrl);

  useEffect(() => {
    setSrc(imageUrl);
  }, [imageUrl]);

  const cost =
    item.estimated_cost_for_two != null
      ? `₹${item.estimated_cost_for_two} for two`
      : "Cost n/a";
  const place = item.neighborhood ? ` · ${item.neighborhood}` : "";
  const cuisineLabel = item.cuisines_display || "Multi-cuisine";
  const reasons = item.match_reasons?.filter(Boolean).slice(0, 4) ?? [];

  return (
    <article className="flex h-full flex-col overflow-hidden rounded-lg border border-light-outline-variant bg-light-surface-container-lowest transition-shadow duration-state-change hover:shadow-md">
      <div className="relative h-52 bg-light-surface-container">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={src}
          alt={`${item.name} — ${cuisineLabel}`}
          className="h-full w-full object-cover"
          loading="lazy"
          onError={() => {
            if (src !== FALLBACK_IMAGE) setSrc(FALLBACK_IMAGE);
          }}
        />
        <span className="absolute bottom-3 left-3 rounded-sm bg-light-primary px-2.5 py-1 font-body text-label-sm text-light-on-primary">
          #{item.rank} pick
        </span>
        <span className="absolute right-3 top-3 rounded-full bg-light-surface-container-lowest px-3 py-1 font-body text-label-sm text-light-on-surface">
          {diningLabel}
        </span>
      </div>

      <div className="flex flex-1 flex-col justify-between gap-gutter-md p-gutter-md">
        <header className="flex items-start justify-between gap-gutter-sm">
          <div className="min-w-0">
            <h2 className="font-headline text-title-lg text-light-on-surface">
              {item.name}
            </h2>
            <p className="font-body text-body-md text-light-on-surface-variant">
              {cuisineLabel}
              {place}
            </p>
            {reasons.length ? (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {reasons.map((reason) => (
                  <span
                    key={reason}
                    className="inline-flex rounded-full border border-light-outline-variant bg-light-surface-container px-2.5 py-0.5 font-body text-label-sm text-light-on-surface"
                  >
                    {reason}
                  </span>
                ))}
              </div>
            ) : null}
            {item.explanation ? (
              <p className="mt-2 font-body text-body-md text-light-on-surface">
                {item.explanation}
              </p>
            ) : null}
          </div>
          {item.rating != null ? (
            <span className="inline-flex shrink-0 items-center gap-1 rounded-sm bg-success px-2 py-0.5 font-mono text-mono-sm tabular-nums text-on-success">
              {item.rating.toFixed(1)}{" "}
              <Icon name="star" className="text-[12px]" filled />
            </span>
          ) : null}
        </header>

        <div className="flex items-center justify-between border-t border-light-outline-variant pt-gutter-sm text-light-on-surface-variant">
          <span className="font-body text-label-lg tabular-nums text-light-on-surface">
            {cost}
          </span>
          {item.url ? (
            <a
              href={item.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-body text-label-sm text-light-primary hover:underline"
            >
              Open on Zomato
              <Icon name="open_in_new" className="text-[14px]" />
            </a>
          ) : (
            <span className="font-body text-label-sm">Bangalore</span>
          )}
        </div>
      </div>
    </article>
  );
}
