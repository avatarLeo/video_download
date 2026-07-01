import os


def get_resource(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), *parts)
