import time
import logging

logger = logging.getLogger(__name__)

class ErrorHandlingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.time()
        try:
            response = self.get_response(request)
            return response
        except Exception as e:
            logger.error(f"Error no controlado: {e}", exc_info=True)
            # Puedes implementar una página de error personalizada o redirección
            return self.process_exception(request, e)
        finally:
            duration = time.time() - start_time
            logger.debug(f"Solicitud {request.path} procesada en {duration:.2f}s")
    
    def process_exception(self, request, exception):
        from django.http import JsonResponse, HttpResponseServerError
        from django.template.loader import render_to_string
        
        if request.accepts('application/json'):
            return JsonResponse({'error': 'Ha ocurrido un error en el servidor'}, status=500)
        
        try:
            return HttpResponseServerError(render_to_string('500.html'))
        except:
            return HttpResponseServerError("<h1>Error 500: Error interno del servidor</h1>")