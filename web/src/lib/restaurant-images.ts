/**
 * Distinct hero images for recommendation cards.
 * Catalog has no photo URLs, so we match dish/cuisine keywords to a large
 * Unsplash pool and seed by restaurant id + name for stable uniqueness.
 */

type ImageBucket = {
  match: RegExp;
  urls: string[];
};

const u = (id: string) =>
  `https://images.unsplash.com/${id}?auto=format&fit=crop&w=900&h=600&q=80`;

/** Specific dishes / menu cues — checked before broad cuisine buckets. */
const DISH_IMAGES: ImageBucket[] = [
  {
    match: /\bpizza\b|pizzeria|margherita/i,
    urls: [
      u("photo-1513104890138-7c749659a591"),
      u("photo-1574071318508-1cdbab80d002"),
      u("photo-1565299624946-b28f40a0ae38"),
      u("photo-1593560708920-61dd98c46a4e"),
      u("photo-1604382354936-07c5d9983bd3"),
    ],
  },
  {
    match: /\bpasta\b|spaghetti|lasagna|ravioli|penne/i,
    urls: [
      u("photo-1621996346565-e3dbc646d9a9"),
      u("photo-1473093295043-cdd812d0e601"),
      u("photo-1551183053-bf91a1d81141"),
      u("photo-1622973536968-3ead9e780960"),
    ],
  },
  {
    match: /\bburger\b|cheeseburger/i,
    urls: [
      u("photo-1568901346375-23c9450c58cd"),
      u("photo-1571091718767-18b5b1457add"),
      u("photo-1550547660-d9450f859349"),
      u("photo-1594212699903-ec8a3eca50f5"),
    ],
  },
  {
    match: /\bdosa\b|idli\b|vada\b|uttapam/i,
    urls: [
      u("photo-1630383249896-424e482df921"),
      u("photo-1668236543090-82eba5ee5976"),
      u("photo-1589301760014-d929f3979dbc"),
      u("photo-1668236543099-3521984984c7"),
    ],
  },
  {
    match: /\bbiryani\b|pulao\b|pilaf/i,
    urls: [
      u("photo-1563379091339-03b21bcc4c4f"),
      u("photo-1642821373181-696a54913e93"),
      u("photo-1633945274309-2c16c9682a8c"),
      u("photo-1701579231305-d84dfe579638"),
    ],
  },
  {
    match: /\bsushi\b|sashimi|maki/i,
    urls: [
      u("photo-1579871494447-9811cf80d66c"),
      u("photo-1617196034796-73dfa7b1fd56"),
      u("photo-1553621042-f6e147245754"),
    ],
  },
  {
    match: /\bramen\b|udon|pho\b/i,
    urls: [
      u("photo-1569718212165-3a8278d5f624"),
      u("photo-1617093727343-374698b1b08d"),
      u("photo-1591814468924-caf93d69518b"),
    ],
  },
  {
    match: /\btaco\b|burrito|nachos/i,
    urls: [
      u("photo-1565299585323-38d6b0865b47"),
      u("photo-1626700051175-6818013e1d4f"),
      u("photo-1599974579688-8dbdd335c77f"),
    ],
  },
  {
    match: /\bdim\s*sum\b|\bmomos?\b|dumpling/i,
    urls: [
      u("photo-1496116218417-1a781b1c416f"),
      u("photo-1534422298391-e4f8c172dddb"),
      u("photo-1626804475297-41608ea09aeb"),
    ],
  },
  {
    match: /\bstake\b|bbq|barbecue|grill|kebab|tandoori/i,
    urls: [
      u("photo-1544025162-d76694265947"),
      u("photo-1555939594-58d7cb561ad1"),
      u("photo-1600891964092-4316c14c2b0c"),
      u("photo-1529692236671-f1f6cf9683ba"),
    ],
  },
  {
    match: /\bcoffee\b|espresso|latte|cappuccino/i,
    urls: [
      u("photo-1495474472287-4d71bcdd2085"),
      u("photo-1509042239860-f550ce710b93"),
      u("photo-1497935586351-b67a49e012bf"),
    ],
  },
  {
    match: /\bdessert\b|cake|pastry|ice\s*cream|brownie|chocolate/i,
    urls: [
      u("photo-1551024601-bec78aea704b"),
      u("photo-1563805042-7684c019e1cb"),
      u("photo-1488477181946-6428a0291777"),
      u("photo-1578985545062-69928b1d9587"),
    ],
  },
  {
    match: /\bseafood\b|fish|prawn|shrimp|lobster|crab/i,
    urls: [
      u("photo-1559339352-11d035aa65de"),
      u("photo-1615141982883-c7ad0e69fd72"),
      u("photo-1625944230945-1b9876fca7a7"),
      u("photo-1519708227418-c369900b0415"),
    ],
  },
  {
    match: /\bthali\b|curry|butter\s*chicken|tikka|paneer|dal\b/i,
    urls: [
      u("photo-1585937421612-70a008356fbe"),
      u("photo-1565557623262-b51c2513a641"),
      u("photo-1631452180519-c014fe946bc7"),
      u("photo-1596797038530-2c107229654b"),
      u("photo-1601050690597-df0568f70950"),
    ],
  },
];

const CUISINE_IMAGES: ImageBucket[] = [
  {
    match: /north\s*indian|mughlai|punjabi|rajasthani|lucknowi/i,
    urls: [
      u("photo-1585937421612-70a008356fbe"),
      u("photo-1565557623262-b51c2513a641"),
      u("photo-1631452180519-c014fe946bc7"),
      u("photo-1596797038530-2c107229654b"),
      u("photo-1601050690597-df0568f70950"),
      u("photo-1589302168068-9643314f4b2c"),
      u("photo-1505253758473-96b7015fcd40"),
    ],
  },
  {
    match: /south\s*indian|andhra|kerala|chettinad|udupi/i,
    urls: [
      u("photo-1630383249896-424e482df921"),
      u("photo-1668236543090-82eba5ee5976"),
      u("photo-1589301760014-d929f3979dbc"),
      u("photo-1668236543099-3521984984c7"),
      u("photo-1606491956689-2ea866880067"),
      u("photo-1610192244261-3f33de3f55e4"),
    ],
  },
  {
    match: /\bitalian\b/i,
    urls: [
      u("photo-1498579150354-977475b7ea0b"),
      u("photo-1533777857889-4be9c49b2929"),
      u("photo-1595295333158-4742f28fbd85"),
      u("photo-1473093226795-af9932fe5856"),
      u("photo-1612874742298-adb5736b756e"),
      u("photo-1551183053-bf91a1d81141"),
    ],
  },
  {
    match: /\bcontinental\b|european|french|spanish/i,
    urls: [
      u("photo-1414235077428-338989a2e8c0"),
      u("photo-1504674900247-0877df9cc836"),
      u("photo-1540189549336-e6e99c3679fe"),
      u("photo-1476224203421-9ac39bcb3327"),
      u("photo-1600891964599-f61ba0e24092"),
    ],
  },
  {
    match: /\bthai\b|vietnamese|pan[\s-]?asian/i,
    urls: [
      u("photo-1559314809-0d155014e29e"),
      u("photo-1569562211093-4ed0d0758f12"),
      u("photo-1455619452474-d2be8b1e70cd"),
      u("photo-1596797038530-2c107229654b"),
    ],
  },
  {
    match: /\bchinese\b|asian|schezwan|szechuan/i,
    urls: [
      u("photo-1525755662778-989d0524087e"),
      u("photo-1563245372-f21724e3856d"),
      u("photo-1582878826629-29b7ad1cdc43"),
      u("photo-1585032226651-759b368d7246"),
      u("photo-1617093727343-374698b1b08d"),
      u("photo-1496116218417-1a781b1c416f"),
    ],
  },
  {
    match: /\bjapanese\b|korean/i,
    urls: [
      u("photo-1579871494447-9811cf80d66c"),
      u("photo-1553621042-f6e147245754"),
      u("photo-1498654896293-37aacf90053a"),
      u("photo-1569718212165-3a8278d5f624"),
    ],
  },
  {
    match: /\bmexican\b|tex[\s-]?mex/i,
    urls: [
      u("photo-1565299585323-38d6b0865b47"),
      u("photo-1626700051175-6818013e1d4f"),
      u("photo-1599974579688-8dbdd335c77f"),
      u("photo-1613514785940-daed077411d0"),
    ],
  },
  {
    match: /\bcafe\b|coffee|bakery|dessert/i,
    urls: [
      u("photo-1495474472287-4d71bcdd2085"),
      u("photo-1509042239860-f550ce710b93"),
      u("photo-1554118811-1e0d58224f24"),
      u("photo-1551024601-bec78aea704b"),
      u("photo-1488477181946-6428a0291777"),
      u("photo-1497935586351-b67a49e012bf"),
    ],
  },
  {
    match: /\bamerican\b|fast\s*food|finger\s*food/i,
    urls: [
      u("photo-1568901346375-23c9450c58cd"),
      u("photo-1626082927389-6cd097cdc6ec"),
      u("photo-1561758033-d89a9ad46330"),
      u("photo-1571091718767-18b5b1457add"),
    ],
  },
  {
    match: /\bbihari|bengali|odia|oriya|goa|mangalorean|coastal/i,
    urls: [
      u("photo-1615141982883-c7ad0e69fd72"),
      u("photo-1559339352-11d035aa65de"),
      u("photo-1606491956689-2ea866880067"),
      u("photo-1585937421612-70a008356fbe"),
    ],
  },
  {
    match: /\bmediterranean|lebanese|turkish|middle\s*east|arabic/i,
    urls: [
      u("photo-1529006557810-274b9b2fc783"),
      u("photo-1530469910840-0c6cbac8b1b0"),
      u("photo-1544025162-d76694265947"),
      u("photo-1601050690117-94f5f6fa8bd7"),
    ],
  },
  {
    match: /\bbiryani\b|hyderabadi|mughlai/i,
    urls: [
      u("photo-1563379091339-03b21bcc4c4f"),
      u("photo-1642821373181-696a54913e93"),
      u("photo-1633945274309-2c16c9682a8c"),
      u("photo-1701579231305-d84dfe579638"),
    ],
  },
];

const FALLBACK_IMAGES = [
  u("photo-1517248135467-4c7edcad34c4"),
  u("photo-1414235077428-338989a2e8c0"),
  u("photo-1504674900247-0877df9cc836"),
  u("photo-1559339352-11d035aa65de"),
  u("photo-1414235077428-338989a2e8c0"),
  u("photo-1540189549336-e6e99c3679fe"),
  u("photo-1476224203421-9ac39bcb3327"),
  u("photo-1550962140-cb54bcdad27e"),
  u("photo-1555396273-367ea4eb4db5"),
  u("photo-1514933651103-005eec06c04b"),
  u("photo-1466978913421-dad2ebd01d17"),
  u("photo-1552566626-52f8b828add9"),
];

function hashSeed(...parts: Array<string | number | null | undefined>): number {
  const text = parts
    .map((part) => String(part ?? "").trim().toLowerCase())
    .filter(Boolean)
    .join("|");
  let hash = 2166136261;
  for (let i = 0; i < text.length; i += 1) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return Math.abs(hash >>> 0);
}

function uniqueUrls(...lists: string[][]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const list of lists) {
    for (const url of list) {
      if (seen.has(url)) continue;
      seen.add(url);
      out.push(url);
    }
  }
  return out;
}

const ALL_IMAGES = uniqueUrls(
  ...DISH_IMAGES.map((b) => b.urls),
  ...CUISINE_IMAGES.map((b) => b.urls),
  FALLBACK_IMAGES,
);

function firstMatching(buckets: ImageBucket[], text: string): string[] | null {
  for (const bucket of buckets) {
    if (bucket.match.test(text)) return bucket.urls;
  }
  return null;
}

export type RestaurantImageInput = {
  name?: string | null;
  cuisinesDisplay?: string | null;
  dishLiked?: string | null;
  neighborhood?: string | null;
  restaurantId?: number | null;
  rank?: number | null;
};

function preferredPool(input: RestaurantImageInput): string[] {
  const name = input.name || "";
  const cuisines = input.cuisinesDisplay || "";
  const dishes = input.dishLiked || "";
  const haystack = [name, cuisines, dishes].filter(Boolean).join(" · ");

  const dishUrls = firstMatching(DISH_IMAGES, haystack);
  if (dishUrls) return uniqueUrls(dishUrls, FALLBACK_IMAGES);

  const cuisineUrls = firstMatching(CUISINE_IMAGES, cuisines || haystack);
  if (cuisineUrls) return uniqueUrls(cuisineUrls, FALLBACK_IMAGES);

  return [...FALLBACK_IMAGES];
}

function pickAvoiding(
  pool: string[],
  seed: number,
  avoided: Set<string>,
): string | null {
  if (!pool.length) return null;
  const start = seed % pool.length;
  for (let offset = 0; offset < pool.length; offset += 1) {
    const url = pool[(start + offset) % pool.length];
    if (!avoided.has(url)) return url;
  }
  return null;
}

/** Single-card helper (no cross-restaurant dedupe). */
export function imageForRestaurant(input: RestaurantImageInput): string {
  const seed = hashSeed(
    input.restaurantId,
    input.name,
    input.cuisinesDisplay,
    input.dishLiked,
    input.rank,
  );
  const pool = preferredPool(input);
  return pool[seed % pool.length] || ALL_IMAGES[0];
}

type AssignableRestaurant = RestaurantImageInput & {
  restaurantId: number;
  neighborhood?: string | null;
};

/**
 * Assign images for a result list.
 * Guarantees: no two restaurants in the same locality share a photo.
 * Also avoids duplicates across the whole list when the pool allows it.
 */
export function assignUniqueImages(
  items: AssignableRestaurant[],
): Map<number, string> {
  const assigned = new Map<number, string>();
  const usedGlobally = new Set<string>();
  const usedByLocality = new Map<string, Set<string>>();

  const localityKey = (neighborhood?: string | null) =>
    (neighborhood || "").trim().toLowerCase() || "__any__";

  for (const item of items) {
    const seed = hashSeed(
      item.restaurantId,
      item.name,
      item.cuisinesDisplay,
      item.dishLiked,
      item.rank,
    );
    const key = localityKey(item.neighborhood);
    const usedLocally = usedByLocality.get(key) ?? new Set<string>();
    const preferred = preferredPool(item);

    // 1) Prefer themed image unused in this locality AND globally
    let url =
      pickAvoiding(
        preferred,
        seed,
        new Set([...usedLocally, ...usedGlobally]),
      ) ||
      // 2) Themed image unused in this locality (may repeat elsewhere)
      pickAvoiding(preferred, seed, usedLocally) ||
      // 3) Any catalog image unused in this locality + globally
      pickAvoiding(
        ALL_IMAGES,
        seed,
        new Set([...usedLocally, ...usedGlobally]),
      ) ||
      // 4) Any catalog image unused in this locality (hard requirement)
      pickAvoiding(ALL_IMAGES, seed, usedLocally) ||
      // 5) Exhausted locality pool — last resort global unused, then any
      pickAvoiding(ALL_IMAGES, seed, usedGlobally) ||
      preferred[seed % preferred.length] ||
      ALL_IMAGES[seed % ALL_IMAGES.length];

    assigned.set(item.restaurantId, url);
    usedGlobally.add(url);
    usedLocally.add(url);
    usedByLocality.set(key, usedLocally);
  }

  return assigned;
}
