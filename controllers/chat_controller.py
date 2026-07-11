from services.chat_service import ChatService


class ChatController:

    @staticmethod
    async def list_chats(current_user_id: str, db):
        return await ChatService.list_chats(current_user_id, db)

    @staticmethod
    async def get_chat(chat_id: str, current_user_id: str, db):
        return await ChatService.get_chat(chat_id, current_user_id, db)

    @staticmethod
    async def initiate_chat(body: dict, current_user_id: str, db):
        return await ChatService.initiate_chat(body, current_user_id, db)

    @staticmethod
    async def send_message(chat_id: str, body: dict, current_user_id: str, db):
        return await ChatService.send_message(chat_id, body, current_user_id, db)

    @staticmethod
    async def accept_pay(chat_id: str, current_user_id: str, db):
        return await ChatService.accept_pay(chat_id, current_user_id, db)

    @staticmethod
    async def send_bargain(chat_id: str, body: dict, current_user_id: str, db):
        return await ChatService.send_bargain(chat_id, body, current_user_id, db)

    @staticmethod
    async def bargain_respond(chat_id: str, body: dict, current_user_id: str, db):
        return await ChatService.bargain_respond(chat_id, body, current_user_id, db)

    @staticmethod
    async def confirm_date(chat_id: str, body: dict, current_user_id: str, db):
        return await ChatService.confirm_date(chat_id, body, current_user_id, db)
