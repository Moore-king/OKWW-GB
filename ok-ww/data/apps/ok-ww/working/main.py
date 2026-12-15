if __name__ == '__main__':
    import os

    from usage_agreement import ensure_agreement

    if not ensure_agreement():
        os._exit(0)  # 不同意使用守则：立即结束进程

    from config import config
    from ok import OK

    config = config
    ok = OK(config)
    ok.start()
