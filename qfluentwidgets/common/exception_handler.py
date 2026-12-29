# coding:utf-8
from copy import deepcopy
from typing import Any, Callable



def exceptionHandler(*default: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """ decorator for exception handling

    Parameters
    ----------
    *default:
        the default value returned when an exception occurs
    """

    def outer(func):

        def inner(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except BaseException:
                value = deepcopy(default)
                if len(value) == 0:
                    return None
                elif len(value) == 1:
                    return value[0]

                return value

        return inner

    return outer
