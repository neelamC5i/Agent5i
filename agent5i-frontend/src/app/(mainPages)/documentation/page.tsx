"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type ThemeTokens = {
  background: string;
  foreground: string;
  card: string;
  cardForeground: string;
  muted: string;
  mutedForeground: string;
  border: string;
  accent: string;
  isDark: boolean;
};

const hslToken = (value: string, fallback: string) => {
  const token = value.trim();
  return token ? `hsl(${token})` : fallback;
};

const getAccentFromThemeClass = (className: string) => {
  if (className.includes("red")) return "#C62828";
  if (className.includes("orange")) return "#D97706";
  if (className.includes("green")) return "#15803D";
  if (className.includes("slate")) return "#334155";
  if (className.includes("dark")) return "#6B2FAD";
  return "#6B2FAD";
};

const readThemeTokens = (): ThemeTokens => {
  const className = document.documentElement.className;
  const isDark = className.includes("dark");
  const styles = getComputedStyle(document.documentElement);

  return {
    background: hslToken(styles.getPropertyValue("--background"), "#F8F4FD"),
    foreground: hslToken(styles.getPropertyValue("--foreground"), "#111827"),
    card: hslToken(styles.getPropertyValue("--card"), "#FFFFFF"),
    cardForeground: hslToken(styles.getPropertyValue("--card-foreground"), "#111827"),
    muted: hslToken(styles.getPropertyValue("--muted"), "#F3F4F6"),
    mutedForeground: hslToken(styles.getPropertyValue("--muted-foreground"), "#6B7280"),
    border: hslToken(styles.getPropertyValue("--border"), "#D1D5DB"),
    accent: getAccentFromThemeClass(className),
    isDark,
  };
};

const injectThemeBridge = (html: string, tokens: ThemeTokens) => {
  const bridge = `
<style id="agent5i-theme-bridge">
  :root {
    --p9: color-mix(in srgb, ${tokens.accent} 42%, #050816 58%);
    --p8: color-mix(in srgb, ${tokens.accent} 55%, #0B1022 45%);
    --p7: color-mix(in srgb, ${tokens.accent} 68%, #0F172A 32%);
    --p6: ${tokens.accent};
    --p5: color-mix(in srgb, ${tokens.accent} 82%, #FFFFFF 18%);
    --p4: color-mix(in srgb, ${tokens.accent} 55%, #FFFFFF 45%);
    --p3: color-mix(in srgb, ${tokens.accent} 35%, #FFFFFF 65%);
    --p2: color-mix(in srgb, ${tokens.accent} 18%, #FFFFFF 82%);
    --p1: color-mix(in srgb, ${tokens.accent} 10%, #FFFFFF 90%);
    --p0: ${tokens.background};

    --g9: ${tokens.foreground};
    --g7: color-mix(in srgb, ${tokens.foreground} 76%, ${tokens.mutedForeground} 24%);
    --g5: ${tokens.mutedForeground};
    --g3: ${tokens.border};
    --g1: ${tokens.muted};

    --white: ${tokens.card};
    --green: #065F46;
    --gbg: #D1FAE5;
    --amber: #92400E;
    --abg: #FEF3C7;
    --red: #991B1B;
    --rbg: #FEE2E2;
  }

  body {
    color: var(--g9);
    background: var(--p0);
  }

  .tb-logo,
  .sec-h,
  .sub-h,
  strong {
    color: var(--g9);
  }

  .tb {
    background: var(--white);
    border-bottom-color: var(--g3);
  }

  .sb {
    background: var(--p8);
  }

  .hero {
    background: linear-gradient(130deg, var(--p9) 0%, var(--p7) 55%, var(--p6) 100%);
  }

  .hero-sub {
    color: rgba(255, 255, 255, 0.86);
  }

  .card,
  .ac,
  .ep,
  table,
  .tw,
  .callout,
  .cb {
    border-color: var(--g3);
  }

  .cb {
    background: color-mix(in srgb, var(--p9) 88%, #0F172A 12%);
  }

  .cb code {
    color: #E9D5FF;
  }

  .cb .c {
    color: #C4B5FD;
    font-style: italic;
  }

  .cpbtn {
    color: rgba(255, 255, 255, 0.9);
    border-color: rgba(255, 255, 255, 0.3);
  }

  ${tokens.isDark ? `
  .card, .ac, .ep, table { background: color-mix(in srgb, var(--white) 92%, #0B1022 8%); }
  tbody tr:hover { background: color-mix(in srgb, var(--g1) 50%, transparent 50%); }
  ` : ""}
</style>`;

  return html.includes("</head>") ? html.replace("</head>", `${bridge}\n</head>`) : `${bridge}${html}`;
};

export default function DocumentationPage() {
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const cleanupRef = useRef<(() => void) | null>(null);
  const [rawHtml, setRawHtml] = useState("");
  const [docHtml, setDocHtml] = useState("");
  const [loadError, setLoadError] = useState("");
  const [themeRevision, setThemeRevision] = useState(0);

  const getTargetId = (value: string | null) => {
    if (!value) return null;
    const match = value.match(/go\('([^']+)'\)/);
    return match?.[1] ?? null;
  };

  const wireIframeInteractions = useCallback(() => {
    const iframe = iframeRef.current;
    if (!iframe) return;

    const doc = iframe.contentDocument;
    const win = iframe.contentWindow;
    if (!doc || !win) return;

    cleanupRef.current?.();
    const cleanups: Array<() => void> = [];

    const sections = Array.from(doc.querySelectorAll<HTMLElement>(".sec"));
    const searchInput = doc.getElementById("srch") as HTMLInputElement | null;
    const navLinks = Array.from(doc.querySelectorAll<HTMLElement>(".nl"));
    const copyButtons = Array.from(doc.querySelectorAll<HTMLButtonElement>(".cpbtn"));
    const searchWrap = doc.querySelector<HTMLElement>(".tb-search");

    let currentMatches: HTMLElement[] = [];
    let activeMatchIndex = -1;
    let lastQuery = "";

    const searchStatus = doc.createElement("span");
    searchStatus.style.cssText = "font-size:11px;color:#6B7280;white-space:nowrap;min-width:70px;text-align:right;";
    searchStatus.textContent = "";
    if (searchWrap) {
      searchWrap.appendChild(searchStatus);
      cleanups.push(() => searchStatus.remove());
    }

    const scrollToMatch = (index: number) => {
      if (!currentMatches.length) return;
      const safeIndex = ((index % currentMatches.length) + currentMatches.length) % currentMatches.length;
      activeMatchIndex = safeIndex;

      const target = currentMatches[safeIndex];
      target.scrollIntoView({ behavior: "smooth", block: "start" });

      sections.forEach((section) => {
        section.style.outline = "";
        section.style.outlineOffset = "";
      });

      target.style.outline = "2px solid #60A5FA";
      target.style.outlineOffset = "6px";

      searchStatus.textContent = `${safeIndex + 1}/${currentMatches.length}`;
    };

    const applySearch = (query: string) => {
      const value = query.trim().toLowerCase();
      currentMatches = [];

      sections.forEach((section) => {
        const isMatch = !value || section.textContent?.toLowerCase().includes(value);
        if (value && isMatch) {
          currentMatches.push(section);
        }

        const isVisible = !value || isMatch;
        section.style.opacity = isVisible ? "1" : "0.25";
        section.style.transition = "opacity .2s";
        if (!isVisible) {
          section.style.outline = "";
          section.style.outlineOffset = "";
        }
      });

      if (!value) {
        activeMatchIndex = -1;
        searchStatus.textContent = "";
        return;
      }

      if (!currentMatches.length) {
        activeMatchIndex = -1;
        searchStatus.textContent = "0/0";
        return;
      }

      if (value !== lastQuery) {
        scrollToMatch(0);
      } else if (activeMatchIndex < 0 || activeMatchIndex >= currentMatches.length) {
        scrollToMatch(0);
      } else {
        searchStatus.textContent = `${activeMatchIndex + 1}/${currentMatches.length}`;
      }

      lastQuery = value;
    };

    if (searchInput) {
      const onInput = () => applySearch(searchInput.value);
      const onKeyDown = (event: KeyboardEvent) => {
        if (event.key !== "Enter") return;
        if (!currentMatches.length) return;
        event.preventDefault();
        const delta = event.shiftKey ? -1 : 1;
        scrollToMatch(activeMatchIndex + delta);
      };

      searchInput.addEventListener("input", onInput);
      searchInput.addEventListener("keydown", onKeyDown);
      cleanups.push(() => searchInput.removeEventListener("input", onInput));
      cleanups.push(() => searchInput.removeEventListener("keydown", onKeyDown));
    }

    copyButtons.forEach((button) => {
      const onCopy = async () => {
        const code = button.nextElementSibling?.textContent ?? "";
        try {
          await navigator.clipboard.writeText(code);
          button.textContent = "Copied!";
          window.setTimeout(() => {
            button.textContent = "Copy";
          }, 1800);
        } catch {
          button.textContent = "Copy failed";
          window.setTimeout(() => {
            button.textContent = "Copy";
          }, 1800);
        }
      };

      button.addEventListener("click", onCopy);
      cleanups.push(() => button.removeEventListener("click", onCopy));
    });

    navLinks.forEach((link) => {
      const targetId = getTargetId(link.getAttribute("onclick"));
      if (!targetId) return;

      const onClick = (event: Event) => {
        event.preventDefault();
        doc.getElementById(targetId)?.scrollIntoView({ behavior: "smooth" });
      };

      link.addEventListener("click", onClick);
      cleanups.push(() => link.removeEventListener("click", onClick));
    });

    const iframeIntersectionObserver = (win as Window & { IntersectionObserver?: typeof IntersectionObserver })
      .IntersectionObserver;

    if (iframeIntersectionObserver) {
      const observer = new iframeIntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            const id = (entry.target as HTMLElement).id;
            navLinks.forEach((link) => link.classList.remove("active"));
            const active = navLinks.find((link) => getTargetId(link.getAttribute("onclick")) === id);
            if (active) active.classList.add("active");
          });
        },
        { threshold: 0.15, rootMargin: "-56px 0px -60% 0px" }
      );

      sections.forEach((section) => observer.observe(section));
      cleanups.push(() => observer.disconnect());
    }

    cleanupRef.current = () => {
      cleanups.forEach((cleanup) => cleanup());
    };
  }, []);

  useEffect(() => {
    const loadDocumentation = async () => {
      try {
        setLoadError("");
        const response = await fetch("/agent5i-docs.html", { cache: "no-store" });
        if (!response.ok) {
          throw new Error(`Failed to load documentation (status ${response.status})`);
        }

        const html = await response.text();
        setRawHtml(html);
      } catch (error) {
        const message = error instanceof Error ? error.message : "Failed to load documentation";
        setLoadError(message);
      }
    };

    loadDocumentation();
  }, []);

  useEffect(() => {
    if (!rawHtml) return;
    const themedHtml = injectThemeBridge(rawHtml, readThemeTokens());
    setDocHtml(themedHtml);
  }, [rawHtml, themeRevision]);

  useEffect(() => {
    return () => {
      cleanupRef.current?.();
    };
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    const observer = new MutationObserver((mutations) => {
      const changedClass = mutations.some((m) => m.type === "attributes" && m.attributeName === "class");
      if (changedClass) {
        setThemeRevision((value) => value + 1);
      }
    });

    observer.observe(root, { attributes: true, attributeFilter: ["class"] });

    return () => observer.disconnect();
  }, []);

  return (
    <div className="h-[calc(100vh-56px)] w-full overflow-hidden bg-background">
      {loadError ? (
        <div className="flex h-full items-center justify-center p-6 text-sm text-destructive">{loadError}</div>
      ) : !docHtml ? (
        <div className="flex h-full items-center justify-center p-6 text-sm text-muted-foreground">
          Loading documentation...
        </div>
      ) : (
        <iframe
          ref={iframeRef}
          title="Agent5i Documentation"
          srcDoc={docHtml}
          className="h-full w-full border-0"
          loading="lazy"
          onLoad={wireIframeInteractions}
        />
      )}
    </div>
  );
}