from aiogram import Dispatcher

from handlers import admin, menu, premium, search, support


def setup_routers(dp: Dispatcher) -> None:
    dp.include_router(menu.router)
    dp.include_router(search.router)
    dp.include_router(premium.router)
    dp.include_router(support.router)
    dp.include_router(admin.router)
