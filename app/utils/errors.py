"""Custom exceptions. Services raise these; main.py turns them into JSON responses."""


class AppError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class InvalidFileError(AppError):
    status_code = 400


class FileTooLargeError(AppError):
    status_code = 413


class UnsupportedFileTypeError(AppError):
    status_code = 415


class PasswordProtectedError(AppError):
    status_code = 422


class EmptyDocumentError(AppError):
    status_code = 422


class DuplicateResumeError(AppError):
    status_code = 409


class NotFoundError(AppError):
    status_code = 404
