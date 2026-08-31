from asgiref.sync import iscoroutinefunction, markcoroutinefunction


class SecurityHeadersMiddleware:
    async_capable = True
    sync_capable = True

    def __init__(self, get_response):
        self.get_response = get_response
        if iscoroutinefunction(self.get_response):
            markcoroutinefunction(self)

    def __call__(self, request):
        if iscoroutinefunction(self):
            return self.__acall__(request)
        response = self.get_response(request)
        self._set_headers(response)
        return response

    async def __acall__(self, request):
        response = await self.get_response(request)
        self._set_headers(response)
        return response

    def _set_headers(self, response):
        response['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'"
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
