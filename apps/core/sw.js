// Service worker (slice F1): keeps the offline page and its files for this release, answers a page request with the offline page only when the network fails, and installs a new release only when a person taps the update button. It never stores a signed-in page or a member's data: the offline card lives in the page's own bv-member-* cache, which no release clears.
"use strict";

const RELEASE = "__RELEASE__";
const PRECACHE = ["__PRECACHE__"];
const CACHE = "bv-release-" + RELEASE;
const OFFLINE = /^\/([A-Za-z_-]+)\/offline\/$/;

self.addEventListener("install", function (event) {
  // No immediate takeover here: a waiting worker is the signal that shows the update button, and a form someone is filling in must never be reloaded under them.
  // Tolerant precache (BV2-8): each file is added on its own, so one failing asset (a 404, a timeout) never fails the whole install and blocks the update. The offline pages are the exception: without them the worker has nothing to answer a failed request with, so a failure there still fails the install and the browser retries it later.
  event.waitUntil(
    caches.open(CACHE).then(function (cache) {
      return Promise.all(
        PRECACHE.map(function (url) {
          const added = cache.add(new Request(url, { cache: "reload", credentials: "omit" }));
          return OFFLINE.test(url) ? added : added.catch(function () {});
        })
      );
    })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches
      .keys()
      .then(function (names) {
        // Only older release caches go. A member cache (bv-member-*) is never touched by a release.
        return Promise.all(
          names
            .filter(function (name) {
              return name.indexOf("bv-release-") === 0 && name !== CACHE;
            })
            .map(function (name) {
              return caches.delete(name);
            })
        );
      })
      .then(function () {
        return self.clients.claim();
      })
  );
});

self.addEventListener("message", function (event) {
  if (event.data && event.data.type === "skip-waiting") self.skipWaiting();
});

function offlineFor(url) {
  const first = url.pathname.split("/")[1] || "";
  const wanted = "/" + first + "/offline/";
  const page = PRECACHE.indexOf(wanted) >= 0 ? wanted : "/en/offline/";
  return caches.open(CACHE).then(function (cache) {
    return cache.match(page);
  });
}

self.addEventListener("fetch", function (event) {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === "navigate") {
    // Network first, always: a page is never answered from a cache while the network works. Only a failed request gets the offline page.
    if (OFFLINE.test(url.pathname)) {
      event.respondWith(
        caches.open(CACHE).then(function (cache) {
          return cache.match(url.pathname).then(function (hit) {
            return hit || fetch(request);
          });
        })
      );
      return;
    }
    event.respondWith(
      fetch(request).catch(function () {
        return offlineFor(url).then(function (page) {
          return page || Response.error();
        });
      })
    );
    return;
  }

  // The files the offline page needs come from this release's cache, so it draws with no network.
  if (PRECACHE.indexOf(url.pathname) >= 0) {
    event.respondWith(
      caches.open(CACHE).then(function (cache) {
        return cache.match(request).then(function (hit) {
          return hit || fetch(request);
        });
      })
    );
  }
});
