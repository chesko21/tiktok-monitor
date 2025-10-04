import asyncio
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, CommentEvent, GiftEvent, LikeEvent

clients = {}
connections = {}
like_counters = {}
gift_leaderboard = {} 

def ensure_set(username: str):
    if username not in connections:
        connections[username] = set()
    return connections[username]

async def is_user_live(username: str):
    client = TikTokLiveClient(unique_id=username)
    try:
        live = await client.is_live()
        if live:
            return {"live": True, "room_id": client.room_id}
        else:
            return {"live": False, "room_id": None}
    except Exception as e:
        return {"live": False, "error": str(e)}

async def broadcast(username: str, message: dict):
    if username not in connections:
        return
    living = set()
    for ws in connections[username]:
        try:
            await ws.send_json(message)
            living.add(ws)
        except Exception:
            pass
    connections[username] = living

async def broadcast_leaderboard(username: str):
    if username not in gift_leaderboard:
        return
    sorted_lb = sorted(
        gift_leaderboard[username].items(), key=lambda x: x[1], reverse=True
    )
    lb_msg = [{"nickname": nick, "total_coin": coin} for nick, coin in sorted_lb]
    await broadcast(username, {"type": "gift_leaderboard", "leaderboard": lb_msg})


async def start_monitor(username: str):
    if username in clients:
        return {"status": "already_running", "username": username}

    client = TikTokLiveClient(unique_id=username)
    clients[username] = client
    like_counters[username] = 0
    gift_leaderboard[username] = {}

    # --- Connect Event ---
    @client.on(ConnectEvent)
    async def on_connect(event):
        await broadcast(username, {
            "type": "connect",
            "room_id": client.room_id,
            "unique_id": event.unique_id
        })

    # --- Comment Event ---
    @client.on(CommentEvent)
    async def on_comment(event):
        user_nickname = getattr(event.user, "nick_name", "Unknown")
        user_unique_id = getattr(event.user, "unique_id", "Unknown")
        user_avatar = getattr(event.user, "avatar_thumb", "")
        await broadcast(username, {
    "type": "comment",
    "user": {"nickname": user_nickname, "unique_id": user_unique_id, "avatar": user_avatar},
    "comment": event.comment
})


    # --- Gift Event ---
    @client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        coin_value = event.gift.diamond_count * event.repeat_count
        user_nickname = getattr(event.user, "nick_name", "Unknown")
        user_unique_id = getattr(event.user, "unique_id", "Unknown")
        user_avatar = getattr(event.user, "avatar_thumb", "")

        # Broadcast gift
        await broadcast(username, {
            "type": "gift",
            "user": {"nickname": user_nickname, "unique_id": user_unique_id, "avatar": user_avatar},
            "gift": event.gift.name,
            "repeat_count": event.repeat_count,
            "coin": coin_value
        })

        # Update leaderboard
        gift_leaderboard[username][user_unique_id] = gift_leaderboard[username].get(user_unique_id, 0) + coin_value
        await broadcast_leaderboard(username)

    # --- Like Event ---
    @client.on(LikeEvent)
    async def on_like(event: LikeEvent):
        nickname = getattr(event.user, "nick_name", "system")
        like_counters[username] += getattr(event, "count", 0)
        await broadcast(username, {
            "type": "like",
            "user": {"nickname": nickname, "unique_id": getattr(event.user, "unique_id", "system")},
            "likes": getattr(event, "count", 0),
            "total_likes": like_counters[username]
        })

    # Start client
    asyncio.create_task(client.start())
    return {"status": "started", "username": username}

async def stop_monitor(username: str):
    if username not in clients:
        return {"status": "not_running", "username": username}

    client = clients.pop(username)
    like_counters.pop(username, None)
    gift_leaderboard.pop(username, None)
    await client.disconnect()
    return {"status": "stopped", "username": username}
