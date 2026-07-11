from database import execute_query
from fastapi import HTTPException
from datetime import datetime
import uuid


def _insert_notification(db, user_id, type, title, body, reference_type, reference_id):
    execute_query(db, """
        INSERT INTO notifications
            (id, user_id, type, title, body, reference_type, reference_id, is_read, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, false, %s)
    """, (str(uuid.uuid4()), user_id, type, title, body,
          reference_type, str(reference_id), datetime.utcnow()))


def _verify_membership(chat, current_user_id: str):
    """Raise 403 if the requesting user is neither poster nor worker."""
    if (str(chat["poster_id"]) != current_user_id
            and str(chat["worker_id"]) != current_user_id):
        raise HTTPException(403, "Not authorised")


class ChatService:

    @staticmethod
    async def list_chats(current_user_id: str, db):
        rows = execute_query(
            db,
            """
            SELECT
                c.id,
                p.title  AS post_title,
                u.name   AS other_name,
                u.photo_url AS other_photo,
                (
                    SELECT content FROM messages
                    WHERE chat_id = c.id
                    ORDER BY sent_at DESC LIMIT 1
                ) AS last_message,
                (
                    SELECT sent_at FROM messages
                    WHERE chat_id = c.id
                    ORDER BY sent_at DESC LIMIT 1
                ) AS last_message_time,
                (
                    SELECT COUNT(*) FROM messages
                    WHERE chat_id = c.id
                      AND sender_id != %s
                ) AS unread_count
            FROM chats c
            JOIN posts p ON p.id = c.post_id
            JOIN users u ON u.id = CASE
                                WHEN c.poster_id = %s THEN c.worker_id
                                ELSE c.poster_id
                             END
            WHERE c.poster_id = %s OR c.worker_id = %s
            ORDER BY last_message_time DESC NULLS LAST, c.created_at DESC
            """,
            (current_user_id, current_user_id, current_user_id, current_user_id),
            fetch="all"
        )

        return {
            "chats": [
                {
                    "chat_id":           str(r["id"]),
                    "other_user": {
                        "name":      r["other_name"],
                        "photo_url": r["other_photo"],
                    },
                    "post": {
                        "title": r["post_title"],
                    },
                    "last_message":      r["last_message"],
                    "last_message_time": r["last_message_time"].isoformat() if r["last_message_time"] else None,
                    "unread_count":      r["unread_count"] or 0,
                }
                for r in (rows or [])
            ]
        }

    @staticmethod
    async def get_chat(chat_id: str, current_user_id: str, db):
        # ── 1. Chat row ──────────────────────────────────────────────────────
        chat = execute_query(
            db,
            """
            SELECT id, application_id, post_id, poster_id, worker_id,
                   bargain_status, agreed_pay,
                   work_date, work_time_slot, work_date_confirmed,
                   agreement_pdf_url, created_at
            FROM chats
            WHERE id = %s
            """,
            (chat_id,),
            fetch="one"
        )
        if not chat:
            raise HTTPException(404, "Chat not found")

        _verify_membership(chat, current_user_id)

        poster_id = str(chat["poster_id"])
        worker_id = str(chat["worker_id"])
        post_id   = str(chat["post_id"])
        other_user_id = worker_id if current_user_id == poster_id else poster_id

        # ── 2. Post ──────────────────────────────────────────────────────────
        post = execute_query(
            db,
            """
            SELECT id, title, description, task_type, pay_per_person,
                   workers_needed, status, area_name, district,
                   work_date, work_time_slot, created_at
            FROM posts
            WHERE id = %s
            """,
            (post_id,),
            fetch="one"
        )
        if not post:
            raise HTTPException(404, "Post not found")

        # ── 3. Other user ────────────────────────────────────────────────────
        other_user = execute_query(
            db,
            """
            SELECT id, name, photo_url, trust_score, trust_badge,
                   area_name, district
            FROM users
            WHERE id = %s
            """,
            (other_user_id,),
            fetch="one"
        )
        if not other_user:
            raise HTTPException(404, "Other user not found")

        # ── 4. Messages ──────────────────────────────────────────────────────
        messages_raw = execute_query(
            db,
            """
            SELECT id, sender_id, content, message_type, sent_at
            FROM messages
            WHERE chat_id = %s
            ORDER BY sent_at ASC
            """,
            (chat_id,),
            fetch="all"
        )

        # ── 5. Current bargain round ─────────────────────────────────────────
        current_bargain = execute_query(
            db,
            """
            SELECT id, chat_id, proposed_by, proposed_amount,
                   round_number, status, created_at
            FROM bargain_rounds
            WHERE chat_id = %s AND status = 'pending'
            ORDER BY round_number DESC
            LIMIT 1
            """,
            (chat_id,),
            fetch="one"
        )

        # ── Serialise ────────────────────────────────────────────────────────
        def _iso(val):
            return val.isoformat() if val else None

        return {
            "chat": {
                "id":                  str(chat["id"]),
                "post_id":             post_id,
                "poster_id":           poster_id,
                "worker_id":           worker_id,
                "bargain_status":      chat["bargain_status"],
                "agreed_pay":          chat["agreed_pay"],
                "work_date":           _iso(chat["work_date"]),
                "work_time_slot":      chat["work_time_slot"],
                "work_date_confirmed": chat["work_date_confirmed"],
                "agreement_pdf_url":   chat["agreement_pdf_url"],
                "created_at":          _iso(chat["created_at"]),
            },
            "post": {
                "id":            str(post["id"]),
                "title":         post["title"],
                "description":   post["description"],
                "task_type":     post["task_type"],
                "pay_per_person": post["pay_per_person"],
                "workers_needed": post["workers_needed"],
                "status":        post["status"],
                "area_name":     post["area_name"],
                "district":      post["district"],
                "work_date":     _iso(post["work_date"]),
                "work_time_slot": post["work_time_slot"],
                "created_at":    _iso(post["created_at"]),
            },
            "other_user": {
                "id":          str(other_user["id"]),
                "name":        other_user["name"],
                "photo_url":   other_user["photo_url"],
                "trust_score": other_user["trust_score"],
                "trust_badge": other_user["trust_badge"],
                "area_name":   other_user["area_name"],
                "district":    other_user["district"],
            },
            "messages": [
                {
                    "id":           str(m["id"]),
                    "sender_id":    str(m["sender_id"]) if m["sender_id"] else None,
                    "content":      m["content"],
                    "message_type": m["message_type"],
                    "sent_at":      _iso(m["sent_at"]),
                }
                for m in (messages_raw or [])
            ],
            "current_bargain": (
                {
                    "id":              str(current_bargain["id"]),
                    "chat_id":         str(current_bargain["chat_id"]),
                    "proposed_by":     str(current_bargain["proposed_by"]),
                    "proposed_amount": current_bargain["proposed_amount"],
                    "round_number":    current_bargain["round_number"],
                    "status":          current_bargain["status"],
                    "created_at":      _iso(current_bargain["created_at"]),
                }
                if current_bargain else None
            ),
        }

    @staticmethod
    async def initiate_chat(body: dict, current_user_id: str, db):
        post_id = body.get("post_id")
        if not post_id:
            raise HTTPException(400, "post_id is required")

        # 1. Fetch post to get poster_id
        post = execute_query(db, "SELECT id, poster_id FROM posts WHERE id = %s", (post_id,), fetch="one")
        if not post:
            raise HTTPException(404, "Post not found")
            
        poster_id = str(post["poster_id"])
        
        if poster_id == current_user_id:
            raise HTTPException(400, "Cannot initiate chat on your own post")

        # 2. Check if a chat already exists for this post and worker
        chat = execute_query(
            db, 
            "SELECT id FROM chats WHERE post_id = %s AND worker_id = %s", 
            (post_id, current_user_id), 
            fetch="one"
        )
        if chat:
            return {"chat_id": str(chat["id"])}
            
        # 3. Check if an application already exists
        application = execute_query(
            db,
            "SELECT id FROM applications WHERE post_id = %s AND worker_id = %s",
            (post_id, current_user_id),
            fetch="one"
        )
        
        now = datetime.utcnow()
        
        try:
            if application:
                application_id = str(application["id"])
            else:
                # Create application implicitly
                application_id = str(uuid.uuid4())
                execute_query(
                    db,
                    """
                    INSERT INTO applications (id, post_id, worker_id, status, created_at)
                    VALUES (%s, %s, %s, 'pending', %s)
                    """,
                    (application_id, post_id, current_user_id, now)
                )
                
            # Create chat
            chat_id = str(uuid.uuid4())
            execute_query(
                db,
                """
                INSERT INTO chats (id, application_id, post_id, poster_id, worker_id, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (chat_id, application_id, post_id, poster_id, current_user_id, now)
            )
            
            # Initial system message
            execute_query(
                db,
                """
                INSERT INTO messages
                    (chat_id, sender_id, content, topic, extension, message_type, sent_at)
                VALUES (%s, %s, %s, '', '', 'system', %s)
                """,
                (chat_id, current_user_id, "Worker expressed interest in the job.", now)
            )
            
            db.commit()
            return {"chat_id": chat_id}
            
        except Exception:
            db.rollback()
            raise

    @staticmethod
    async def send_message(chat_id: str, body: dict, current_user_id: str, db):
        content      = body.get("content", "").strip()
        message_type = body.get("message_type", "text")

        if not content:
            raise HTTPException(400, "content is required")

        # ── Verify membership ────────────────────────────────────────────────
        chat = execute_query(
            db,
            "SELECT id, poster_id, worker_id FROM chats WHERE id = %s",
            (chat_id,),
            fetch="one"
        )
        if not chat:
            raise HTTPException(404, "Chat not found")

        _verify_membership(chat, current_user_id)

        # ── Insert message ───────────────────────────────────────────────────
        message_id = str(uuid.uuid4())
        now        = datetime.utcnow()

        execute_query(
            db,
            """
            INSERT INTO messages
                (chat_id, sender_id, content, topic, extension, message_type, sent_at)
            VALUES (%s, %s, %s, '', '', %s, %s)
            """,
            (chat_id, current_user_id, content, message_type, now)
        )

        # ── Notify the other participant ─────────────────────────────────────
        poster_id = str(chat["poster_id"])
        worker_id = str(chat["worker_id"])
        recipient_id = worker_id if current_user_id == poster_id else poster_id

        _insert_notification(
            db,
            recipient_id,
            "new_message",
            "New message",
            content[:80],          # keep notification body short
            "chat",
            chat_id
        )

        return {
            "id":           message_id,
            "chat_id":      chat_id,
            "sender_id":    current_user_id,
            "content":      content,
            "message_type": message_type,
            "sent_at":      now.isoformat(),
        }

    @staticmethod
    async def accept_pay(chat_id: str, current_user_id: str, db):
        # ── Fetch & verify ───────────────────────────────────────────────────
        chat = execute_query(
            db,
            """
            SELECT c.id, c.poster_id, c.worker_id,
                   c.bargain_status, c.post_id,
                   p.pay_per_person, p.title
            FROM chats c
            JOIN posts p ON p.id = c.post_id
            WHERE c.id = %s
            """,
            (chat_id,),
            fetch="one"
        )
        if not chat:
            raise HTTPException(404, "Chat not found")

        _verify_membership(chat, current_user_id)

        if chat["bargain_status"] not in ("not_started",):
            raise HTTPException(400, "Pay already locked or bargaining in progress")

        agreed_pay   = chat["pay_per_person"]
        poster_id    = str(chat["poster_id"])
        worker_id    = str(chat["worker_id"])
        recipient_id = worker_id if current_user_id == poster_id else poster_id
        now          = datetime.utcnow()

        try:
            # ── 1. Lock pay on chat ──────────────────────────────────────────
            execute_query(
                db,
                """
                UPDATE chats
                SET bargain_status = 'skipped',
                    agreed_pay     = %s
                WHERE id = %s
                """,
                (agreed_pay, chat_id)
            )

            # ── 2. System message ────────────────────────────────────────────
            execute_query(
                db,
                """
                INSERT INTO messages
                    (chat_id, sender_id, content, topic, extension, message_type, sent_at)
                VALUES (%s, %s, %s, '', '', 'system', %s)
                """,
                (
                    chat_id, current_user_id,
                    f"Pay accepted at \u20b9{agreed_pay}/day",
                    now
                )
            )

            # ── 3. Notification ──────────────────────────────────────────────
            _insert_notification(
                db, recipient_id,
                "pay_accepted",
                "Pay accepted",
                f"Pay locked at \u20b9{agreed_pay}/day for: {chat['title']}",
                "chat", chat_id
            )

            db.commit()
        except Exception:
            db.rollback()
            raise

        return {"agreed_pay": agreed_pay}

    @staticmethod
    async def send_bargain(chat_id: str, body: dict, current_user_id: str, db):
        proposed_amount = body.get("proposed_amount")
        if not proposed_amount or int(proposed_amount) <= 0:
            raise HTTPException(400, "proposed_amount is required and must be positive")
        proposed_amount = int(proposed_amount)

        # ── Fetch & verify ───────────────────────────────────────────────────
        chat = execute_query(
            db,
            """
            SELECT c.id, c.poster_id, c.worker_id,
                   c.bargain_status, c.post_id,
                   p.pay_per_person, p.title
            FROM chats c
            JOIN posts p ON p.id = c.post_id
            WHERE c.id = %s
            """,
            (chat_id,),
            fetch="one"
        )
        if not chat:
            raise HTTPException(404, "Chat not found")

        _verify_membership(chat, current_user_id)

        if chat["bargain_status"] not in ("not_started", "in_progress"):
            raise HTTPException(400, "Bargaining is not open")

        # ── Guard: no pending round already open ─────────────────────────────
        pending = execute_query(
            db,
            """
            SELECT id FROM bargain_rounds
            WHERE chat_id = %s AND status = 'pending'
            LIMIT 1
            """,
            (chat_id,),
            fetch="one"
        )
        if pending:
            raise HTTPException(400, "A bargain round is already pending")

        # ── Guard: max 3 rounds ──────────────────────────────────────────────
        round_count = execute_query(
            db,
            "SELECT COUNT(*) AS cnt FROM bargain_rounds WHERE chat_id = %s",
            (chat_id,),
            fetch="one"
        )
        next_round = (round_count["cnt"] if round_count else 0) + 1
        if next_round > 3:
            raise HTTPException(400, "Maximum bargain rounds (3) reached")

        poster_id    = str(chat["poster_id"])
        worker_id    = str(chat["worker_id"])
        recipient_id = worker_id if current_user_id == poster_id else poster_id
        bargain_id   = str(uuid.uuid4())
        now          = datetime.utcnow()

        try:
            # ── 1. Insert bargain_round ──────────────────────────────────────
            execute_query(
                db,
                """
                INSERT INTO bargain_rounds
                    (id, chat_id, proposed_by, proposed_amount,
                     round_number, status, created_at)
                VALUES (%s, %s, %s, %s, %s, 'pending', %s)
                """,
                (bargain_id, chat_id, current_user_id,
                 proposed_amount, next_round, now)
            )

            # ── 2. Update chat status ────────────────────────────────────────
            execute_query(
                db,
                """
                UPDATE chats
                SET bargain_status = 'in_progress'
                WHERE id = %s
                """,
                (chat_id,)
            )

            # ── 3. Bargain offer message ─────────────────────────────────────
            execute_query(
                db,
                """
                INSERT INTO messages
                    (chat_id, sender_id, content, topic, extension, message_type, sent_at)
                VALUES (%s, %s, %s, '', '', 'text', %s)
                """,
                (
                    chat_id, current_user_id,
                    f"Counter offer: \u20b9{proposed_amount}/day "
                    f"(Round {next_round} of 3)",
                    now
                )
            )

            # ── 4. Notification ──────────────────────────────────────────────
            _insert_notification(
                db, recipient_id,
                "bargain_offer",
                "New counter offer",
                f"\u20b9{proposed_amount}/day proposed for: {chat['title']}",
                "chat", chat_id
            )

            db.commit()
        except Exception:
            db.rollback()
            raise

        return {
            "bargain_round": {
                "id":              bargain_id,
                "chat_id":         chat_id,
                "proposed_by":     current_user_id,
                "proposed_amount": proposed_amount,
                "round_number":    next_round,
                "status":          "pending",
                "created_at":      now.isoformat(),
            }
        }

    @staticmethod
    async def bargain_respond(chat_id: str, body: dict, current_user_id: str, db):
        action          = body.get("action")
        bargain_round_id = body.get("bargain_round_id")

        if action not in ("accept", "reject"):
            raise HTTPException(400, "action must be 'accept' or 'reject'")
        if not bargain_round_id:
            raise HTTPException(400, "bargain_round_id is required")

        # ── Fetch bargain round ──────────────────────────────────────────────
        bargain = execute_query(
            db,
            """
            SELECT id, chat_id, proposed_by, proposed_amount, round_number, status
            FROM bargain_rounds
            WHERE id = %s AND chat_id = %s
            """,
            (bargain_round_id, chat_id),
            fetch="one"
        )
        if not bargain:
            raise HTTPException(404, "Bargain round not found")
        if bargain["status"] != "pending":
            raise HTTPException(400, "Bargain round is no longer pending")

        # ── Fetch chat + post in one query ───────────────────────────────────
        chat = execute_query(
            db,
            """
            SELECT c.id, c.poster_id, c.worker_id,
                   c.bargain_status, c.post_id,
                   p.pay_per_person, p.title
            FROM chats c
            JOIN posts p ON p.id = c.post_id
            WHERE c.id = %s
            """,
            (chat_id,),
            fetch="one"
        )
        if not chat:
            raise HTTPException(404, "Chat not found")

        _verify_membership(chat, current_user_id)

        # Responder must NOT be the one who proposed this round
        if str(bargain["proposed_by"]) == current_user_id:
            raise HTTPException(403, "Cannot respond to your own offer")

        poster_id    = str(chat["poster_id"])
        worker_id    = str(chat["worker_id"])
        recipient_id = worker_id if current_user_id == poster_id else poster_id
        now          = datetime.utcnow()

        # ════════════════════════════════════════════════════════════════════
        # ACCEPT
        # ════════════════════════════════════════════════════════════════════
        if action == "accept":
            agreed_pay = bargain["proposed_amount"]

            try:
                # 1. Close the bargain round
                execute_query(
                    db,
                    "UPDATE bargain_rounds SET status = 'accepted' WHERE id = %s",
                    (bargain_round_id,)
                )

                # 2. Lock pay on chat
                execute_query(
                    db,
                    """
                    UPDATE chats
                    SET bargain_status = 'agreed',
                        agreed_pay     = %s
                    WHERE id = %s
                    """,
                    (agreed_pay, chat_id)
                )

                # 3. bargain_accept message
                execute_query(
                    db,
                    """
                    INSERT INTO messages
                        (chat_id, sender_id, content, topic, extension, message_type, sent_at)
                    VALUES (%s, %s, %s, '', '', 'system', %s)
                    """,
                    (
                        chat_id, current_user_id,
                        f"Pay locked at \u20b9{agreed_pay}/day \u2014 both agreed",
                        now
                    )
                )

                # 4. Notification to the proposer
                _insert_notification(
                    db, recipient_id,
                    "bargain_accepted",
                    "Offer accepted",
                    f"Pay locked at \u20b9{agreed_pay}/day for: {chat['title']}",
                    "chat", chat_id
                )

                db.commit()
            except Exception:
                db.rollback()
                raise

            return {"agreed_pay": agreed_pay, "next_bargain": None}

        # ════════════════════════════════════════════════════════════════════
        # REJECT
        # ════════════════════════════════════════════════════════════════════
        round_number = bargain["round_number"]

        if round_number >= 3:
            # Final round rejected — revert to original posted pay
            fallback_pay = chat["pay_per_person"]

            try:
                # 1. Close the bargain round as rejected
                execute_query(
                    db,
                    "UPDATE bargain_rounds SET status = 'rejected' WHERE id = %s",
                    (bargain_round_id,)
                )

                # 2. Revert chat to original pay
                execute_query(
                    db,
                    """
                    UPDATE chats
                    SET bargain_status = 'skipped',
                        agreed_pay     = %s
                    WHERE id = %s
                    """,
                    (fallback_pay, chat_id)
                )

                # 3. System message
                execute_query(
                    db,
                    """
                    INSERT INTO messages
                        (chat_id, sender_id, content, topic, extension, message_type, sent_at)
                    VALUES (%s, %s, %s, '', '', 'system', %s)
                    """,
                    (
                        chat_id, current_user_id,
                        f"Bargaining ended. Pay reverted to \u20b9{fallback_pay}/day",
                        now
                    )
                )

                db.commit()
            except Exception:
                db.rollback()
                raise

            return {"next_bargain": None}

        else:
            # Rounds remaining — reject and leave bargaining open
            try:
                # 1. Close the bargain round as rejected
                execute_query(
                    db,
                    "UPDATE bargain_rounds SET status = 'rejected' WHERE id = %s",
                    (bargain_round_id,)
                )

                # 2. System message
                execute_query(
                    db,
                    """
                    INSERT INTO messages
                        (chat_id, sender_id, content, topic, extension, message_type, sent_at)
                    VALUES (%s, %s, %s, '', '', 'system', %s)
                    """,
                    (
                        chat_id, current_user_id,
                        f"Offer of \u20b9{bargain['proposed_amount']}/day was declined",
                        now
                    )
                )

                db.commit()
            except Exception:
                db.rollback()
                raise

            return {"next_bargain": None}

    @staticmethod
    async def confirm_date(chat_id: str, body: dict, current_user_id: str, db):
        work_date      = body.get("work_date")
        work_time_slot = body.get("work_time_slot")

        if not work_date:
            raise HTTPException(400, "work_date is required")
        if not work_time_slot:
            raise HTTPException(400, "work_time_slot is required")

        # ── Fetch chat + post + both users in three queries ────────────────────
        chat = execute_query(
            db,
            """
            SELECT c.id, c.poster_id, c.worker_id,
                   c.bargain_status, c.agreed_pay, c.work_date_confirmed,
                   c.post_id,
                   p.title, p.description, p.task_type, p.post_category,
                   p.pay_per_person, p.area_name, p.district
            FROM chats c
            JOIN posts p ON p.id = c.post_id
            WHERE c.id = %s
            """,
            (chat_id,),
            fetch="one"
        )
        if not chat:
            raise HTTPException(404, "Chat not found")

        _verify_membership(chat, current_user_id)

        if chat["bargain_status"] not in ("agreed", "skipped"):
            raise HTTPException(400, "Pay must be locked before confirming a date")
        if chat["work_date_confirmed"]:
            raise HTTPException(400, "Work date already confirmed")

        poster_id = str(chat["poster_id"])
        worker_id = str(chat["worker_id"])

        poster = execute_query(
            db,
            "SELECT id, name FROM users WHERE id = %s",
            (poster_id,),
            fetch="one"
        )
        worker = execute_query(
            db,
            "SELECT id, name FROM users WHERE id = %s",
            (worker_id,),
            fetch="one"
        )
        if not poster or not worker:
            raise HTTPException(404, "User not found")

        # ── Generate PDF before the transaction (pure I/O, no DB) ────────────
        from services.pdf_service import PdfService

        # Build a merged dict so PdfService sees work_date / work_time_slot
        chat_for_pdf = dict(chat)
        chat_for_pdf["work_date"]      = work_date
        chat_for_pdf["work_time_slot"] = work_time_slot

        pdf_url = PdfService.generate_agreement(
            chat_id   = chat_id,
            chat      = chat_for_pdf,
            post      = chat_for_pdf,   # same JOIN row contains all post columns
            poster    = dict(poster),
            worker    = dict(worker),
        )

        now = datetime.utcnow()

        try:
            # ── 1. Update chat ──────────────────────────────────────────────────
            execute_query(
                db,
                """
                UPDATE chats
                SET work_date           = %s,
                    work_time_slot      = %s,
                    work_date_confirmed = true,
                    agreement_pdf_url   = %s
                WHERE id = %s
                """,
                (work_date, work_time_slot, pdf_url, chat_id)
            )

            # ── 2. System message ────────────────────────────────────────────
            execute_query(
                db,
                """
                INSERT INTO messages
                    (chat_id, sender_id, content, topic, extension, message_type, sent_at)
                VALUES (%s, %s, %s, '', '', 'system', %s)
                """,
                (
                    chat_id, current_user_id,
                    f"Work confirmed for {work_date} ({work_time_slot}). "
                    f"Agreement generated.",
                    now
                )
            )

            # ── 3. Notify poster ──────────────────────────────────────────────
            _insert_notification(
                db, poster_id,
                "date_confirmed",
                "Work date confirmed",
                f"Work date set for {work_date} for: {chat['title']}",
                "chat", chat_id
            )

            # ── 4. Notify worker ──────────────────────────────────────────────
            _insert_notification(
                db, worker_id,
                "date_confirmed",
                "Work date confirmed",
                f"Work date set for {work_date} for: {chat['title']}",
                "chat", chat_id
            )

            db.commit()
        except Exception:
            db.rollback()
            raise

        return {"agreement_pdf_url": pdf_url}
