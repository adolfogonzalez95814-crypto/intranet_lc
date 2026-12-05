from .base import *  # noqa: F403
from .base import build_databases, env, env_list

DEBUG = env("DEBUG", default="true").lower() in ("1", "true", "yes", "on")
SECRET_KEY = env("SECRET_KEY", default="insegura-solo-para-desarrollo")
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
DATABASES = build_databases(host_required=False)
