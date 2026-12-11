class StoreError(Exception):
    """A business rule was broken.

    code is stable and safe for tests; message is shown to the user (Bahasa Indonesia);
    status is the HTTP status the API returns.
    """

    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
