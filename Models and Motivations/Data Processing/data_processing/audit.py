"""Compatibility import and module entry point for the feature audit.

The implementation lives in data_processing.validation.audit. Returning that
module also preserves callers that patch its constants or functions.
"""
import sys

from .validation import audit as _implementation

if __name__ == '__main__':
    _implementation.main()
else:
    sys.modules[__name__] = _implementation
