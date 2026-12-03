"""业务异常：可直接展示给用户的错误。"""


class BusinessError(Exception):
    """业务规则不满足（库存不足、参数非法等）。"""
