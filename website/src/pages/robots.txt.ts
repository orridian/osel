import type { APIRoute } from "astro";

// Generated at build time so the sitemap URL follows OSEL_SITE / OSEL_BASE
// (a static robots.txt pointed crawlers at a placeholder domain).
export const GET: APIRoute = ({ site }) => {
  const base = import.meta.env.BASE_URL.replace(/\/?$/, "/");
  const sitemap = new URL(`${base}sitemap-index.xml`, site).href;
  return new Response(`User-agent: *\nAllow: /\n\nSitemap: ${sitemap}\n`, {
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
};
