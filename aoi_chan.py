import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# Logging Setup
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Database/State Placeholder (In production, use SQLite, PostgreSQL, or MongoDB)
group_settings = {}
user_history = {}  # Tracks history since July 11, 2026
custom_filters = {}

BOT_TOKEN = "8884160612:AAFDlRQ-0IhDyPmcjrPhijD7JzX4oIg4XUM"

# Helper Function: Check Admin Status
async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    member = await context.bot.get_chat_member(chat_id, user_id)
    return member.status in ['creator', 'administrator']

# 1. Calculator Commands
async def cmd_calculator(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    args = context.args
    if args and args[0].lower() in ['on', 'off']:
        state = args[0].lower() == 'on'
        group_settings.setdefault(chat_id, {})['calculator'] = state
        await update.message.reply_text(f"Calculator status: `{state}` (Mono output enabled for auto-copy)", parse_mode='Markdown')

# 2. Forward Block Handler
async def handle_forward_block(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if group_settings.get(chat_id, {}).get('forwardblock', False):
        if not await is_admin(update, context):
            await update.message.delete()
            warning = await update.message.reply_text("Forwarding messages is not allowed in this group.")
            context.job_queue.run_once(delete_message_job, 15, data={'chat_id': chat_id, 'message_id': warning.message_id})

# 3. Track User Changes
async def track_user_changes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = update.effective_user
    if group_settings.get(chat_id, {}).get('track', False):
        # Store tracking info (tracked from 11 July 2026)
        user_history.setdefault(user.id, []).append({
            'date': '2026-07-11',
            'username': user.username,
            'first_name': user.first_name
        })

# 4. Check Tracking Details
async def cmd_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if update.message.reply_to_message:
        user_id = update.message.reply_to_message.from_user.id
    
    history = user_history.get(user_id, [])
    if not history:
        await update.message.reply_text("No history recorded starting from 11 July 2026.")
        return

    text = "<b>User History Log (From 11 July 2026):</b>\n"
    for item in history:
        text += f"• Name: {item['first_name']} | @{item['username']}\n"
    await update.message.reply_text(text, parse_mode='HTML')

# 5. Joined Delete
async def handle_joined_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if group_settings.get(chat_id, {}).get('joineddelete', False):
        if update.message.new_chat_members:
            await update.message.delete()

# 6. ID Copy / MLBB ID System with Inline Buttons
async def cmd_idcopy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    args = context.args
    if args and args[0].lower() in ['on', 'off']:
        group_settings.setdefault(chat_id, {})['idcopy'] = (args[0].lower() == 'on')
        await update.message.reply_text(f"ID Copy feature set to: {args[0]}")

async def send_mlbb_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("Copy ID 📋", callback_data="copy_id")]]
    
    # Check if paid replydone is enabled
    chat_id = update.effective_chat.id
    if group_settings.get(chat_id, {}).get('replydone', False):
        keyboard.append([
            InlineKeyboardButton("Delete ❌", callback_data="delete_msg"),
            InlineKeyboardButton("Confirm ✅", callback_data="confirm_msg")
        ])
    
    markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Here is the requested ID:", reply_markup=markup)

# Button Callback Handler
async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "copy_id":
        await query.message.reply_text("`12345678 (9999)`", parse_mode="Markdown")
    elif query.data == "delete_msg":
        await query.message.delete()
    elif query.data == "confirm_msg":
        chat_id = query.message.chat_id
        text = group_settings.get(chat_id, {}).get('replydone_text', "ထည့်ပြီးပါပြီရှင့်✔️\nကျေးဇူးတင်ပါတယ်ရှင့်\nနောက်လည်းလာခဲ့ပါအုံးနော်")
        await query.message.reply_text(text)

# 7. Moderation Commands (Ban, Unban, Kick, Mute)
async def cmd_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return
    
    target_user = None
    if update.message.reply_to_message:
        target_user = update.message.reply_to_message.from_user.id

    if target_user:
        await context.bot.ban_chat_member(update.effective_chat.id, target_user)
        await update.message.reply_text("Member successfully banned.")

async def cmd_unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return
    if update.message.reply_to_message:
        target_user = update.message.reply_to_message.from_user.id
        await context.bot.unban_chat_member(update.effective_chat.id, target_user)
        await update.message.reply_text("Member unbanned.")

async def cmd_kick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return
    if update.message.reply_to_message:
        target_user = update.message.reply_to_message.from_user.id
        await context.bot.ban_chat_member(update.effective_chat.id, target_user)
        await context.bot.unban_chat_member(update.effective_chat.id, target_user)
        await update.message.reply_text("Member kicked.")

# Helper Job for Timers
async def delete_message_job(context: ContextTypes.DEFAULT_TYPE):
    job_data = context.job.data
    await context.bot.delete_message(chat_id=job_data['chat_id'], message_id=job_data['message_id'])

# Main Application Entrypoint
def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("calculator", cmd_calculator))
    app.add_handler(CommandHandler("check", cmd_check))
    app.add_handler(CommandHandler("idcopy", cmd_idcopy))
    app.add_handler(CommandHandler("ban", cmd_ban))
    app.add_handler(CommandHandler("unban", cmd_unban))
    app.add_handler(CommandHandler("kick", cmd_kick))

    # Handlers
    app.add_handler(CallbackQueryHandler(handle_buttons))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, handle_joined_delete))
    app.add_handler(MessageHandler(filters.FORWARDED, handle_forward_block))

    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()