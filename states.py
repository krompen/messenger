from aiogram.fsm.state import State, StatesGroup


class CheckStates(StatesGroup):
    waiting_username = State()


class SearchStates(StatesGroup):
    waiting_pattern = State()


class SupportStates(StatesGroup):
    waiting_message = State()


class AdminStates(StatesGroup):
    broadcast = State()
    give_premium = State()
    give_searches = State()
    set_role = State()
    ban = State()
    find_user = State()
    reply_ticket = State()
