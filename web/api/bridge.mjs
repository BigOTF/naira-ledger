const backend = "https://naira-ledger-i3cj.onrender.com";
const marker = "x-ledger";

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const method = request.method;
    const read = method === "GET" || method === "HEAD";
    if (!read && (request.headers.get("origin") !== url.origin ||
        request.headers.get(marker) !== "1")) {
      return new Response("Invalid request origin", { status: 403 });
    }
    const endpoint = url.searchParams.get("endpoint") ||
      url.pathname.slice("/api/".length);
    if (!/^[a-zA-Z0-9_-]+(\/[a-zA-Z0-9_-]+)*$/.test(endpoint) ||
        endpoint === "bridge" || (marker === "x-ledger" && !/^(account\/|session$|history$|logout$|transactions$|flags$|upload$|ask$|category$|privacy$|report$)/.test(endpoint))) {
      return new Response(null, { status: 404 });
    }
    url.searchParams.delete("endpoint");
    const target = new URL("/" + endpoint, backend);
    target.search = url.search;
    const headers = new Headers();
    for (const key of ["cookie", "content-type", "accept", "authorization", marker]) {
      const value = request.headers.get(key);
      if (value) headers.set(key, value);
    }
    if (!read) headers.set("origin", backend);
    const response = await fetch(target, {
      method, headers, redirect: "manual",
      body: read ? undefined : await request.arrayBuffer(),
    });
    const outgoing = new Headers({ "cache-control": "private, no-store" });
    for (const key of ["content-type", "content-disposition", "retry-after"]) {
      const value = response.headers.get(key);
      if (value) outgoing.set(key, value);
    }
    for (const cookie of response.headers.getSetCookie()) outgoing.append("set-cookie", cookie);
    return new Response(response.body, { status: response.status, headers: outgoing });
  },
};
