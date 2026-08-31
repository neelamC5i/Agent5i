import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const isTokenValid = (token: string) => {
    if (!token) return false;
    try {
        const payload = JSON.parse(atob(token.split(".")[1]));
        return payload.exp * 1000 > Date.now(); // Check expiration
    } catch (error) {
        return false;
    }
};

// Routes that require a valid auth token. The middleware runs on every path
// (see config.matcher below) so it can intercept forged Server Action probes,
// but the auth redirect must only apply to these protected routes.
const protectedRoutes = [
    "/home",
    "/agent",
    "/documentation",
    "/recipe/active",
    "/recipe/inactive",
    "/tools",
    "/useraccess",
    "/vault",
    "/workspace",
    "/planner",
];

const isProtectedRoute = (pathname: string) =>
    protectedRoutes.some(
        (route) => pathname === route || pathname.startsWith(`${route}/`)
    );

export function middleware(request: NextRequest) {
    // This app does not define any Next.js Server Actions. Automated scanners
    // probe deployments by POSTing a forged "Next-Action" header, which crashes
    // Next 14.2's server-action handler ("Cannot read properties of undefined
    // (reading 'workers')"). Reject those requests early with a clean response.
    if (request.headers.has("next-action")) {
        return new NextResponse(null, { status: 400 });
    }

    if (!isProtectedRoute(request.nextUrl.pathname)) {
        return NextResponse.next();
    }

    // Read the token from cookies
    const token = request.cookies.get("access-token")?.value;

    // Validate the token
    if (token && isTokenValid(token)) {
        return NextResponse.next(); // Allow the request to proceed
    }

    // Redirect unauthenticated users
    const loginUrl = new URL("/", request.url);
    loginUrl.searchParams.set("next", request.nextUrl.pathname);
    return NextResponse.redirect(loginUrl);
}

export const config = {
    // Run on all routes except Next internals and static assets so the
    // Next-Action guard above can catch probes targeting any path.
    matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
