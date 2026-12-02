import os
import re
import json
import html
import discord
from discord.ext import commands, tasks
from discord import app_commands, ui, Embed, SelectOption
from typing import List, Dict
import asyncpg
import aiohttp
import asyncio
from datetime import datetime, timedelta, time as dtime, timezone
from bs4 import BeautifulSoup
import psutil
from flask import Flask, jsonify, Response, abort
from threading import Thread
import time

# === Helper function for UTC time ===
def utcnow():
    """Возвращает текущее время в UTC (заменяет устаревший datetime.utcnow())"""
    return datetime.now(timezone.utc)

# === Config ===
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
STEAM_API_KEY = os.getenv('STEAM_API_KEY')
DATABASE_URL = os.getenv('DATABASE_URL')
EPIC_API_URL = 'https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions'
DISCOUNT_CHANNEL_ID = int(os.getenv('DISCOUNT_CHANNEL_ID', '0'))
EPIC_CHANNEL_ID = int(os.getenv('EPIC_CHANNEL_ID', '0'))
LOG_CHANNEL_ID = int(os.getenv('LOG_CHANNEL_ID', '0'))
PORT = int(os.getenv('PORT', '10000'))
BIND_TTL_HOURS = int(os.getenv('BIND_TTL_HOURS', '24'))
CACHE_TTL = timedelta(hours=2)
VERIFIED_ROLE = "steam verified"

# === Локализация ===
TEXTS = {
    'en': {
        'not_verified': '❌ You need to link your Steam first! Use `/link_steam`',
        'already_linked': 'ℹ️ You already linked this profile.',
        'cooldown': '⏳ Try again in {hours}h.',
        'invalid_url': '❌ Invalid Steam profile URL.',
        'profile_unavailable': '❌ Profile is unavailable.',
        'confirm_link': 'Do you want to link profile **{name}** as **{discord_name}**?',
        'link_success': '✅ Profile `{name}` linked! Loaded {count} games.',
        'link_cancelled': '❌ Linking cancelled.',
        'not_your_request': 'This is not your request.',
        'profile_not_found': 'ℹ️ Profile not found.',
        'unlink_success': '✅ Profile unlinked.',
        'no_players': 'Nobody plays this game.',
        'no_common_games': 'No games found that all players own.',
        'common_games_title': 'Steam Library - Common Games ({count})',
        'participants': 'Players',
        'page': 'Page {current}/{total}',
        'yes': 'Yes',
        'no': 'No',
        'lang_set': '✅ Language set to English',
        'choose_lang': 'Choose server language:',
        'cmd_link_steam': 'link_steam',
        'cmd_link_desc': 'Link your Steam profile',
        'cmd_link_param': 'Steam profile URL',
        'cmd_unlink_steam': 'unlink_steam',
        'cmd_unlink_desc': 'Unlink Steam',
        'cmd_find_teammates': 'find_teammates',
        'cmd_find_desc': 'Find players',
        'cmd_find_param': 'Game name',
        'cmd_common_games': 'common_games',
        'cmd_common_desc': 'Show common games',
        'cmd_common_param': 'User to compare',
        'hours_visible': '✅ Visible',
        'hours_hidden': '👁️ Hidden',
        'sort_alphabetical': '🔤 Alphabetical',
        'sort_total_hours': '📊 By Total Playtime',
        'sort_your_hours': "⭐ By {user}'s Playtime",
        'timeout_expired': '⏰ This menu has expired',
        'confirmation_expired': '⏰ Confirmation expired',
        'privacy_note': '🔒 Privacy',
        'privacy_text': 'Your profile must be **public** to sync games',
        'profile_info': 'Profile',
        'next_steps': '📊 Next Steps',
        'next_steps_text': '• Use `/common_games` to find games with friends\n• Use `/find_teammates` to find players for a game\n• Your games will sync automatically every 24h',
        'profile_linked': 'Steam Bot • Profile linked',
        'no_profile': 'ℹ️ No Profile Found',
        'no_profile_text': "You don't have a Steam profile linked.\n\nUse `/link_steam` to link your profile!",
        'profile_unlinked_title': '✅ Profile Unlinked',
        'profile_unlinked_desc': 'Your Steam profile has been successfully unlinked.',
        'previous_profile': 'Previous profile',
        'games_removed': '🎮 Games removed',
        'all_synced': 'All synced games',
        'role_removed': '🎖️ Role removed',
        'want_relink': '💡 Want to link again?',
        'relink_text': 'You can re-link your profile anytime using `/link_steam`',
        'ranks': '🏅 Ranks',
        'ranks_text': '🏆 500h+ • 💎 200h+ • ⭐ 100h+ • ✨ 50h+ • 🎯 10h+ • 🆕 <10h',
        'requested_by': 'Requested by',
        'note': 'ℹ️ Note',
        'showing_top': 'Showing top 15 of {total} players',
        'found_players': 'Found {count} player(s)',
        'select_game': '🎮 Select a game',
        'type_to_search': 'Type to search for games...',
        'no_games_found': 'No games found matching "{query}"',
        'cmd_invite_player': 'invite_player',
        'cmd_invite_desc': 'Send a lobby invitation to a player',
        'cmd_invite_param_user': 'Player to invite',
        'cmd_invite_param_lobby': 'Steam lobby link (steam://joinlobby/...)',
        'cmd_create_lobby': 'create_lobby',
        'cmd_create_lobby_desc': 'Create a public lobby announcement',
        'cmd_create_lobby_param': 'Steam lobby link (steam://joinlobby/...)',
        'invalid_lobby_link': '❌ Invalid Steam lobby link! Format: `steam://joinlobby/APPID/LOBBYID/STEAMID`',
        'game_not_found': '❌ Could not find game information for this lobby.',
        'invite_sent': '✅ Invitation sent to {user}!',
        'lobby_created': '✅ Lobby announcement posted!',
        'invite_title': '🎮 Game Invitation',
        'invite_description': '**{inviter}** invites you to play **{game}**!',
        'lobby_title': '🎮 Lobby Open',
        'lobby_description': '**{creator}** is looking for players in **{game}**!',
        'join_button': '🎮 Join Lobby',
        'lobby_info': 'Click the button below to join the lobby',
        'invitation_from': 'Invitation from',
        'lobby_by': 'Lobby by',
        'checking_profile': '🔍 Checking your Steam profile for active lobby...',
        'no_lobby_found': '❌ No active lobby found in your Steam profile!\n\n**How to fix:**\n1. Create a lobby in your game\n2. Make sure your Steam profile is **public**\n3. Make sure you\'re **in the lobby** when using this command\n4. The game must support Steam lobbies',
        'profile_private': '❌ Your Steam profile is private!\n\nPlease set your profile to **public** in Steam settings:\nProfile → Edit Profile → Privacy Settings → My Profile: Public',
        'not_in_game': '❌ You are not currently in a game!\n\nPlease start a game and create a lobby first.',
        'game_no_lobby': '❌ The game you\'re playing doesn\'t have an active joinable lobby.\n\nMake sure:\n• You created a lobby in the game\n• The lobby is set to "Friends Can Join" or "Public"\n• The game supports Steam lobbies',
    },
    'ru': {
        'not_verified': '❌ Сначала привяжите Steam! Используйте `/привязать_steam`',
        'already_linked': 'ℹ️ Вы уже привязали этот профиль.',
        'cooldown': '⏳ Попробуйте снова через {hours}ч.',
        'invalid_url': '❌ Некорректная ссылка на профиль Steam.',
        'profile_unavailable': '❌ Профиль недоступен.',
        'confirm_link': 'Подтверждаете привязку профиля **{name}** как **{discord_name}**?',
        'link_success': '✅ Профиль `{name}` привязан! Загружено {count} игр.',
        'link_cancelled': '❌ Привязка отменена.',
        'not_your_request': 'Это не ваш запрос.',
        'profile_not_found': 'ℹ️ Профиль не найден.',
        'unlink_success': '✅ Профиль отвязан.',
        'no_players': 'Никто не играет в эту игру.',
        'no_common_games': 'Нет игр, которые есть у всех игроков.',
        'common_games_title': 'Библиотека Steam - Общие игры ({count})',
        'participants': 'Игроки',
        'page': 'Стр. {current}/{total}',
        'yes': 'Да',
        'no': 'Нет',
        'lang_set': '✅ Язык установлен: Русский',
        'choose_lang': 'Выберите язык сервера:',
        'cmd_link_steam': 'привязать_steam',
        'cmd_link_desc': 'Привязать профиль Steam',
        'cmd_link_param': 'Ссылка на профиль Steam',
        'cmd_unlink_steam': 'отвязать_steam',
        'cmd_unlink_desc': 'Отвязать Steam',
        'cmd_find_teammates': 'найти_тиммейтов',
        'cmd_find_desc': 'Найти игроков',
        'cmd_find_param': 'Название игры',
        'cmd_common_games': 'общие_игры',
        'cmd_common_desc': 'Показать общие игры',
        'cmd_common_param': 'Пользователь для сравнения',
        'hours_visible': '✅ Видимо',
        'hours_hidden': '👁️ Скрыто',
        'sort_alphabetical': '🔤 По алфавиту',
        'sort_total_hours': '📊 По общему времени',
        'sort_your_hours': "⭐ По времени {user}",
        'timeout_expired': '⏰ Это меню истекло',
        'confirmation_expired': '⏰ Подтверждение истекло',
        'privacy_note': '🔒 Приватность',
        'privacy_text': 'Ваш профиль должен быть **публичным** для синхронизации игр',
        'profile_info': 'Профиль',
        'next_steps': '📊 Следующие шаги',
        'next_steps_text': '• Используйте `/общие_игры` для поиска игр с друзьями\n• Используйте `/найти_тиммейтов` для поиска игроков\n• Ваши игры будут синхронизироваться автоматически каждые 24ч',
        'profile_linked': 'Steam Bot • Профиль привязан',
        'no_profile': 'ℹ️ Профиль не найден',
        'no_profile_text': "У вас нет привязанного профиля Steam.\n\nИспользуйте `/привязать_steam` для привязки!",
        'profile_unlinked_title': '✅ Профиль отвязан',
        'profile_unlinked_desc': 'Ваш профиль Steam успешно отвязан.',
        'previous_profile': 'Предыдущий профиль',
        'games_removed': '🎮 Игры удалены',
        'all_synced': 'Все синхронизированные игры',
        'role_removed': '🎖️ Роль удалена',
        'want_relink': '💡 Хотите привязать снова?',
        'relink_text': 'Вы можете перепривязать профиль в любое время используя `/привязать_steam`',
        'ranks': '🏅 Ранги',
        'ranks_text': '🏆 500ч+ • 💎 200ч+ • ⭐ 100ч+ • ✨ 50ч+ • 🎯 10ч+ • 🆕 <10ч',
        'requested_by': 'Запросил',
        'note': 'ℹ️ Примечание',
        'showing_top': 'Показано топ 15 из {total} игроков',
        'found_players': 'Найдено {count} игрок(ов)',
        'select_game': '🎮 Выберите игру',
        'type_to_search': 'Начните вводить название игры...',
        'no_games_found': 'Не найдено игр по запросу "{query}"',
        'cmd_invite_player': 'пригласить_игрока',
        'cmd_invite_desc': 'Отправить приглашение в лобби игроку',
        'cmd_invite_param_user': 'Игрок для приглашения',
        'cmd_invite_param_lobby': 'Ссылка на лобби Steam (steam://joinlobby/...)',
        'cmd_create_lobby': 'создать_лобби',
        'cmd_create_lobby_desc': 'Создать публичное объявление о лобби',
        'cmd_create_lobby_param': 'Ссылка на лобби Steam (steam://joinlobby/...)',
        'invalid_lobby_link': '❌ Неверная ссылка на лобби Steam! Формат: `steam://joinlobby/APPID/LOBBYID/STEAMID`',
        'game_not_found': '❌ Не удалось найти информацию об игре для этого лобби.',
        'invite_sent': '✅ Приглашение отправлено {user}!',
        'lobby_created': '✅ Объявление о лобби опубликовано!',
        'invite_title': '🎮 Приглашение в игру',
        'invite_description': '**{inviter}** приглашает вас поиграть в **{game}**!',
        'lobby_title': '🎮 Лобби открыто',
        'lobby_description': '**{creator}** ищет игроков в **{game}**!',
        'join_button': '🎮 Присоединиться к лобби',
        'lobby_info': 'Нажмите на кнопку ниже, чтобы присоединиться к лобби',
        'invitation_from': 'Приглашение от',
        'lobby_by': 'Лобби создал',
        'checking_profile': '🔍 Проверяю ваш профиль Steam на активное лобби...',
        'no_lobby_found': '❌ Активное лобби не найдено в вашем профиле Steam!\n\n**Как исправить:**\n1. Создайте лобби в игре\n2. Убедитесь что ваш профиль Steam **публичный**\n3. Убедитесь что вы **в лобби** при использовании команды\n4. Игра должна поддерживать Steam лобби',
        'profile_private': '❌ Ваш профиль Steam приватный!\n\nПожалуйста, установите профиль как **публичный** в настройках Steam:\nПрофиль → Редактировать профиль → Настройки приватности → Мой профиль: Публичный',
        'not_in_game': '❌ Вы сейчас не в игре!\n\nПожалуйста, запустите игру и создайте лобби сначала.',
        'game_no_lobby': '❌ В игре, в которую вы играете, нет активного доступного лобби.\n\nУбедитесь что:\n• Вы создали лобби в игре\n• Лобби установлено как "Друзья могут присоединиться" или "Публичное"\n• Игра поддерживает Steam лобби',
    },
    'ua': {
        'not_verified': "❌ Спочатку прив'яжіть Steam! Використовуйте `/привязати_steam`",
        'already_linked': "ℹ️ Ви вже прив'язали цей профіль.",
        'cooldown': '⏳ Спробуйте знову через {hours}год.',
        'invalid_url': '❌ Некоректне посилання на профіль Steam.',
        'profile_unavailable': '❌ Профіль недоступний.',
        'confirm_link': "Підтверджуєте прив'язку профілю **{name}** як **{discord_name}**?",
        'link_success': "✅ Профіль `{name}` прив'язано! Завантажено {count} ігор.",
        'link_cancelled': "❌ Прив'язку скасовано.",
        'not_your_request': 'Це не ваш запит.',
        'profile_not_found': 'ℹ️ Профіль не знайдено.',
        'unlink_success': "✅ Профіль відв'язано.",
        'no_players': 'Ніхто не грає в цю гру.',
        'no_common_games': 'Немає ігор, які є у всіх гравців.',
        'common_games_title': 'Бібліотека Steam - Спільні ігри ({count})',
        'participants': 'Гравці',
        'page': 'Стор. {current}/{total}',
        'yes': 'Так',
        'no': 'Ні',
        'lang_set': '✅ Мову встановлено: Українська',
        'choose_lang': 'Оберіть мову сервера:',
        'cmd_link_steam': 'привязати_steam',
        'cmd_link_desc': "Прив'язати профіль Steam",
        'cmd_link_param': 'Посилання на профіль Steam',
        'cmd_unlink_steam': 'відвязати_steam',
        'cmd_unlink_desc': "Від'язати Steam",
        'cmd_find_teammates': 'знайти_тіммейтів',
        'cmd_find_desc': 'Знайти гравців',
        'cmd_find_param': 'Назва гри',
        'cmd_common_games': 'спільні_ігри',
        'cmd_common_desc': 'Показати спільні ігри',
        'cmd_common_param': 'Користувач для порівняння',
        'hours_visible': '✅ Видимо',
        'hours_hidden': '👁️ Приховано',
        'sort_alphabetical': '🔤 За алфавітом',
        'sort_total_hours': '📊 За загальним часом',
        'sort_your_hours': "⭐ За часом {user}",
        'timeout_expired': '⏰ Це меню закінчилось',
        'confirmation_expired': '⏰ Підтвердження закінчилось',
        'privacy_note': '🔒 Приватність',
        'privacy_text': 'Ваш профіль має бути **публічним** для синхронізації ігор',
        'profile_info': 'Профіль',
        'next_steps': '📊 Наступні кроки',
        'next_steps_text': '• Використовуйте `/спільні_ігри` для пошуку ігор з друзями\n• Використовуйте `/знайти_тіммейтів` для пошуку гравців\n• Ваші ігри будуть синхронізуватись автоматично кожні 24г',
        'profile_linked': "Steam Bot • Профіль прив'язано",
        'no_profile': 'ℹ️ Профіль не знайдено',
        'no_profile_text': "У вас немає прив'язаного профілю Steam.\n\nВикористовуйте `/привязати_steam` для прив'язки!",
        'profile_unlinked_title': "✅ Профіль відв'язано",
        'profile_unlinked_desc': "Ваш профіль Steam успішно відв'язано.",
        'previous_profile': 'Попередній профіль',
        'games_removed': '🎮 Ігри видалено',
        'all_synced': 'Всі синхронізовані ігри',
        'role_removed': '🎖️ Роль видалено',
        'want_relink': "💡 Хочете прив'язати знову?",
        'relink_text': "Ви можете перепривʼязати профіль в будь-який час використовуючи `/привязати_steam`",
        'ranks': '🏅 Ранги',
        'ranks_text': '🏆 500г+ • 💎 200г+ • ⭐ 100г+ • ✨ 50г+ • 🎯 10г+ • 🆕 <10г',
        'requested_by': 'Запитав',
        'note': 'ℹ️ Примітка',
        'showing_top': 'Показано топ 15 з {total} гравців',
        'found_players': 'Знайдено {count} гравець(ів)',
        'select_game': '🎮 Оберіть гру',
        'type_to_search': 'Почніть вводити назву гри...',
        'no_games_found': 'Не знайдено ігор за запитом "{query}"',
        'cmd_invite_player': 'запросити_гравця',
        'cmd_invite_desc': 'Надіслати запрошення в лобі гравцю',
        'cmd_invite_param_user': 'Гравець для запрошення',
        'cmd_invite_param_lobby': 'Посилання на лобі Steam (steam://joinlobby/...)',
        'cmd_create_lobby': 'створити_лобі',
        'cmd_create_lobby_desc': 'Створити публічне оголошення про лобі',
        'cmd_create_lobby_param': 'Посилання на лобі Steam (steam://joinlobby/...)',
        'invalid_lobby_link': '❌ Невірне посилання на лобі Steam! Формат: `steam://joinlobby/APPID/LOBBYID/STEAMID`',
        'game_not_found': '❌ Не вдалося знайти інформацію про гру для цього лобі.',
        'invite_sent': '✅ Запрошення надіслано {user}!',
        'lobby_created': '✅ Оголошення про лобі опубліковано!',
        'invite_title': '🎮 Запрошення в гру',
        'invite_description': '**{inviter}** запрошує вас пограти в **{game}**!',
        'lobby_title': '🎮 Лобі відкрито',
        'lobby_description': '**{creator}** шукає гравців в **{game}**!',
        'join_button': '🎮 Приєднатися до лобі',
        'lobby_info': 'Натисніть на кнопку нижче, щоб приєднатися до лобі',
        'invitation_from': 'Запрошення від',
        'lobby_by': 'Лобі створив',
        'checking_profile': '🔍 Перевіряю ваш профіль Steam на активне лобі...',
        'no_lobby_found': '❌ Активне лобі не знайдено у вашому профілі Steam!\n\n**Як виправити:**\n1. Створіть лобі в грі\n2. Переконайтесь що ваш профіль Steam **публічний**\n3. Переконайтесь що ви **в лобі** при використанні команди\n4. Гра повинна підтримувати Steam лобі',
        'profile_private': '❌ Ваш профіль Steam приватний!\n\nБудь ласка, встановіть профіль як **публічний** в налаштуваннях Steam:\nПрофіль → Редагувати профіль → Налаштування приватності → Мій профіль: Публічний',
        'not_in_game': '❌ Ви зараз не в грі!\n\nБудь ласка, запустіть гру і створіть лобі спочатку.',
        'game_no_lobby': '❌ У грі, в яку ви граєте, немає активного доступного лобі.\n\nПереконайтесь що:\n• Ви створили лобі в грі\n• Лобі встановлено як "Друзі можуть приєднатися" або "Публічне"\n• Гра підтримує Steam лобі',
    }
}

# === Тексты для лобби (дополняют TEXTS) ===
LOBBY_TEXTS = {
    'en': {
        'not_in_game': '❌ You are not currently in a game!\n\nStart a game and create a lobby first. Also make sure **Game details** are set to **Public** in Steam: Profile → Edit Profile → Privacy Settings.',
        'lobby_api_error': '❌ Steam is not responding right now. Please try again in a minute.',
        'lobby_cooldown': '⏳ Please wait {seconds}s before using this command again.',
        'lobby_post_failed': '❌ I could not post in this channel. Check my permissions (Send Messages, Embed Links).',
        'invite_invalid_target': '❌ You can\'t invite yourself or a bot.',
        'invite_dm_closed': '❌ Could not send the invitation to {user}. They may have DMs disabled.',
        'lobby_expired': 'Lobby announcement expired',
        'lobby_copy_btn': 'Copy Link',
        'lobby_help_btn': 'Help',
        'lobby_copy_msg': '**📋 Your link:**\n```\n{link}\n```\n• PC: press `Win+R`, paste and hit Enter\n• Or paste it into your browser address bar',
        'lobby_help_title': '❓ How to join a Steam lobby',
        'lobby_help_pc_name': '🖥️ PC',
        'lobby_help_pc_value': '• Click **Join Lobby** (opens a page that launches Steam)\n• Or **Copy Link** → `Win+R` → paste → Enter',
        'lobby_help_mobile_name': '📱 Mobile',
        'lobby_help_mobile_value': 'Steam lobbies can only be joined from a PC. Copy the link and send it to yourself.',
        'lobby_help_trouble_name': '⚠️ Troubleshooting',
        'lobby_help_trouble_value': '• Steam must be running\n• You must own the game\n• The lobby may already be full or closed',
        'lobby_info_name': '🎮 Game Information',
        'lobby_info_value': '**Game:** {game}\n**Host:** {host}',
        'lobby_how_to_join_name': '🔗 How to Join',
        'lobby_how_to_join_value': '**1.** Click **Join Lobby** below\n**2.** Or press **Copy Link**, then `Win+R` → paste → Enter',
        'lobby_direct_link_name': '📎 Direct Link',
    },
    'ru': {
        'not_in_game': '❌ Вы сейчас не в игре!\n\nЗапустите игру и создайте лобби. Также проверьте, что **Игровые данные** открыты (**Публичные**) в Steam: Профиль → Редактировать профиль → Настройки приватности.',
        'lobby_api_error': '❌ Steam сейчас не отвечает. Попробуйте ещё раз через минуту.',
        'lobby_cooldown': '⏳ Подождите {seconds} сек. перед повторным использованием команды.',
        'lobby_post_failed': '❌ Не удалось отправить сообщение в этот канал. Проверьте мои права (отправка сообщений, встраивание ссылок).',
        'invite_invalid_target': '❌ Нельзя пригласить самого себя или бота.',
        'invite_dm_closed': '❌ Не удалось отправить приглашение {user}. Возможно, у игрока закрыты личные сообщения.',
        'lobby_expired': 'Объявление о лобби устарело',
        'lobby_copy_btn': 'Копировать ссылку',
        'lobby_help_btn': 'Помощь',
        'lobby_copy_msg': '**📋 Ваша ссылка:**\n```\n{link}\n```\n• ПК: нажмите `Win+R`, вставьте ссылку и Enter\n• Или вставьте её в адресную строку браузера',
        'lobby_help_title': '❓ Как зайти в лобби Steam',
        'lobby_help_pc_name': '🖥️ ПК',
        'lobby_help_pc_value': '• Нажмите **Присоединиться к лобби** (откроется страница, которая запустит Steam)\n• Или **Копировать ссылку** → `Win+R` → вставить → Enter',
        'lobby_help_mobile_name': '📱 Телефон',
        'lobby_help_mobile_value': 'В лобби Steam можно зайти только с ПК. Скопируйте ссылку и отправьте её себе.',
        'lobby_help_trouble_name': '⚠️ Если не работает',
        'lobby_help_trouble_value': '• Steam должен быть запущен\n• У вас должна быть эта игра\n• Лобби могло заполниться или закрыться',
        'lobby_info_name': '🎮 Информация об игре',
        'lobby_info_value': '**Игра:** {game}\n**Хост:** {host}',
        'lobby_how_to_join_name': '🔗 Как присоединиться',
        'lobby_how_to_join_value': '**1.** Нажмите **Присоединиться к лобби** ниже\n**2.** Или **Копировать ссылку**, затем `Win+R` → вставить → Enter',
        'lobby_direct_link_name': '📎 Прямая ссылка',
    },
    'ua': {
        'not_in_game': '❌ Ви зараз не в грі!\n\nЗапустіть гру і створіть лобі. Також перевірте, що **Ігрові дані** відкриті (**Публічні**) в Steam: Профіль → Редагувати профіль → Налаштування приватності.',
        'lobby_api_error': '❌ Steam зараз не відповідає. Спробуйте ще раз за хвилину.',
        'lobby_cooldown': '⏳ Зачекайте {seconds} сек. перед повторним використанням команди.',
        'lobby_post_failed': '❌ Не вдалося надіслати повідомлення в цей канал. Перевірте мої права (надсилання повідомлень, вбудовування посилань).',
        'invite_invalid_target': '❌ Не можна запросити себе або бота.',
        'invite_dm_closed': '❌ Не вдалося надіслати запрошення {user}. Можливо, у гравця закриті особисті повідомлення.',
        'lobby_expired': 'Оголошення про лобі застаріло',
        'lobby_copy_btn': 'Копіювати посилання',
        'lobby_help_btn': 'Допомога',
        'lobby_copy_msg': '**📋 Ваше посилання:**\n```\n{link}\n```\n• ПК: натисніть `Win+R`, вставте посилання і Enter\n• Або вставте його в адресний рядок браузера',
        'lobby_help_title': '❓ Як зайти в лобі Steam',
        'lobby_help_pc_name': '🖥️ ПК',
        'lobby_help_pc_value': '• Натисніть **Приєднатися до лобі** (відкриється сторінка, яка запустить Steam)\n• Або **Копіювати посилання** → `Win+R` → вставити → Enter',
        'lobby_help_mobile_name': '📱 Телефон',
        'lobby_help_mobile_value': 'До лобі Steam можна приєднатися лише з ПК. Скопіюйте посилання і надішліть собі.',
        'lobby_help_trouble_name': '⚠️ Якщо не працює',
        'lobby_help_trouble_value': '• Steam має бути запущений\n• У вас має бути ця гра\n• Лобі могло заповнитися або закритися',
        'lobby_info_name': '🎮 Інформація про гру',
        'lobby_info_value': '**Гра:** {game}\n**Хост:** {host}',
        'lobby_how_to_join_name': '🔗 Як приєднатися',
        'lobby_how_to_join_value': '**1.** Натисніть **Приєднатися до лобі** нижче\n**2.** Або **Копіювати посилання**, потім `Win+R` → вставити → Enter',
        'lobby_direct_link_name': '📎 Пряме посилання',
    },
}
for _lang, _texts in LOBBY_TEXTS.items():
    TEXTS[_lang].update(_texts)

# === Intents ===
INTENTS = discord.Intents.default()
INTENTS.members = True
INTENTS.presences = True
INTENTS.message_content = True
INTENTS.reactions = True

# === Bot Setup ===
bot = commands.Bot(command_prefix='/', intents=INTENTS)
db_pool: asyncpg.Pool = None

# === Cache ===
steam_cache = {}
PAGINATION_VIEWS = {}
server_langs = {}

# === Flask Keep-Alive ===
app = Flask(__name__)
bot_ready = False

@app.route('/')
def index():
    return jsonify({
        'status': 'ok',
        'bot_ready': bot_ready,
        'timestamp': utcnow().isoformat()
    })

@app.route('/health')
def health():
    return jsonify({
        'status': 'healthy' if bot_ready else 'starting',
        'uptime': time.time()
    })

# === Redirect-страницы для steam:// (Discord не принимает steam:// в link-кнопках) ===
_REDIRECT_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Opening Steam…</title>
<style>
body{{font-family:system-ui,sans-serif;background:#1b2838;color:#c7d5e0;display:flex;
align-items:center;justify-content:center;min-height:100vh;margin:0;text-align:center}}
a.btn{{display:inline-block;margin-top:16px;padding:12px 24px;background:#66c0f4;color:#1b2838;
border-radius:4px;text-decoration:none;font-weight:600}}
code{{display:block;margin-top:16px;color:#8f98a0;word-break:break-all}}
</style></head>
<body><div>
<h2>Opening Steam…</h2>
<p>If nothing happens, make sure Steam is running and click the button.</p>
<a class="btn" href="{link}">Join</a>
<code>{link}</code>
</div>
<script>setTimeout(function(){{ window.location.href = {link_js}; }}, 300);</script>
</body></html>"""


def _redirect_page(steam_link: str) -> Response:
    page = _REDIRECT_PAGE.format(link=html.escape(steam_link, quote=True), link_js=json.dumps(steam_link))
    resp = Response(page, mimetype='text/html')
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['X-Robots-Tag'] = 'noindex'
    return resp


@app.route('/join/<int:appid>/<int:lobby_id>/<int:steam_id>')
def join_lobby_redirect(appid: int, lobby_id: int, steam_id: int):
    return _redirect_page(f'steam://joinlobby/{appid}/{lobby_id}/{steam_id}')


@app.route('/connect/<addr>')
def connect_server_redirect(addr: str):
    if not re.fullmatch(r'(?:\d{1,3}\.){3}\d{1,3}:\d{1,5}', addr):
        abort(400)
    return _redirect_page(f'steam://connect/{addr}')


def run_flask():
    app.run(host='0.0.0.0', port=PORT)

# === Helpers ===
STEAM_URL_REGEX = re.compile(r'^(?:https?://)?steamcommunity\.com/(?:id|profiles)/([\w\-]+)/?$')

def t(guild_id: int, key: str, **kwargs) -> str:
    lang = server_langs.get(guild_id, 'en')
    text = TEXTS.get(lang, TEXTS['en']).get(key, key)
    return text.format(**kwargs) if kwargs else text

async def init_db():
    global db_pool
    db_pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=10)
    
    async with db_pool.acquire() as conn:
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS profiles (
                discord_id BIGINT PRIMARY KEY,
                steam_url TEXT,
                last_bound TIMESTAMP
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS games (
                discord_id BIGINT,
                appid INTEGER,
                game_name TEXT,
                playtime INTEGER,
                icon_hash TEXT,
                PRIMARY KEY (discord_id, appid)
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS server_settings (
                guild_id BIGINT PRIMARY KEY,
                language TEXT DEFAULT 'en'
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS sent_sales (
                game_link TEXT PRIMARY KEY,
                discount_end TIMESTAMP
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS sent_epic (
                game_title TEXT PRIMARY KEY,
                offer_end TIMESTAMP
            )
        ''')
        
        rows = await conn.fetch('SELECT guild_id, language FROM server_settings')
        for row in rows:
            server_langs[row['guild_id']] = row['language']
    
    print("✓ Database pool created and tables verified")

async def resolve_steamid(identifier: str) -> str | None:
    if identifier.isdigit():
        return identifier
    async with aiohttp.ClientSession() as session:
        async with session.get(
            'https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/',
            params={'key': STEAM_API_KEY, 'vanityurl': identifier}
        ) as resp:
            if resp.ok:
                data = await resp.json()
                return data.get('response', {}).get('steamid')
    return None

async def fetch_owned_games(steamid: str) -> dict:
    now = utcnow()
    if steamid in steam_cache and now - steam_cache[steamid][0] < CACHE_TTL:
        return steam_cache[steamid][1]
    
    async with aiohttp.ClientSession() as session:
        async with session.get(
            'https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/',
            params={
                'key': STEAM_API_KEY,
                'steamid': steamid,
                'include_appinfo': 'true',
                'include_played_free_games': 'true'
            }
        ) as resp:
            if resp.ok:
                data = await resp.json()
                games = data.get('response', {}).get('games', [])
                result = {}
                for g in games:
                    appid = g['appid']
                    name = g['name']
                    hours = g['playtime_forever'] // 60
                    icon_hash = g.get('img_icon_url', '')
                    result[appid] = (name, hours, icon_hash)
                steam_cache[steamid] = (now, result)
                return result
    return {}

def parse_steam_url(url: str) -> str | None:
    m = STEAM_URL_REGEX.match(url)
    return m.group(1) if m else None

async def has_verified_role(member: discord.Member) -> bool:
    return any(r.name.lower() == VERIFIED_ROLE.lower() for r in member.roles)

async def ensure_verified_role(guild: discord.Guild) -> discord.Role:
    role = discord.utils.get(guild.roles, name=VERIFIED_ROLE)
    if not role:
        try:
            role = await guild.create_role(
                name=VERIFIED_ROLE,
                color=discord.Color.blue(),
                reason="Auto-created by Steam Bot"
            )
            print(f"Created role '{VERIFIED_ROLE}' in guild {guild.name}")
        except discord.Forbidden:
            print(f"Missing permissions to create role in {guild.name}")
    return role

# === Database Functions ===
async def get_profile(discord_id: int):
    async with db_pool.acquire() as conn:
        return await conn.fetchrow('SELECT * FROM profiles WHERE discord_id = $1', discord_id)

async def save_profile(discord_id: int, steam_url: str):
    async with db_pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO profiles (discord_id, steam_url, last_bound)
            VALUES ($1, $2, NOW())
            ON CONFLICT (discord_id) DO UPDATE SET steam_url = $2, last_bound = NOW()
        ''', discord_id, steam_url)

async def delete_profile(discord_id: int):
    async with db_pool.acquire() as conn:
        await conn.execute('DELETE FROM profiles WHERE discord_id = $1', discord_id)

async def save_games(discord_id: int, games: dict):
    async with db_pool.acquire() as conn:
        await conn.execute('DELETE FROM games WHERE discord_id = $1', discord_id)
        if games:
            await conn.executemany('''
                INSERT INTO games (discord_id, appid, game_name, playtime, icon_hash)
                VALUES ($1, $2, $3, $4, $5)
            ''', [(discord_id, appid, name, hrs, icon) for appid, (name, hrs, icon) in games.items()])

async def get_all_games() -> dict:
    async with db_pool.acquire() as conn:
        rows = await conn.fetch('SELECT discord_id, appid, game_name, playtime, icon_hash FROM games')
        data = {}
        for row in rows:
            uid = row['discord_id']
            data.setdefault(uid, {})[row['appid']] = {
                'name': row['game_name'], 
                'hrs': row['playtime'],
                'icon': row.get('icon_hash', '')
            }
        return data

async def get_games_by_name(game_name: str):
    async with db_pool.acquire() as conn:
        return await conn.fetch(
            'SELECT discord_id, playtime FROM games WHERE LOWER(game_name) = LOWER($1)',
            game_name
        )

async def search_games_by_user(discord_id: int, query: str, limit: int = 25):
    """Поиск игр пользователя по частичному совпадению"""
    async with db_pool.acquire() as conn:
        return await conn.fetch('''
            SELECT appid, game_name, icon_hash 
            FROM games 
            WHERE discord_id = $1 AND LOWER(game_name) LIKE LOWER($2)
            ORDER BY playtime DESC
            LIMIT $3
        ''', discord_id, f'%{query}%', limit)

async def get_game_info_by_appid(appid: int):
    """Получает информацию об игре по appid из базы данных"""
    async with db_pool.acquire() as conn:
        return await conn.fetchrow('''
            SELECT game_name, icon_hash 
            FROM games 
            WHERE appid = $1 
            LIMIT 1
        ''', appid)

# === Steam Lobby ===
LOBBY_LINK_RE = re.compile(r'steam://joinlobby/(\d+)/(\d+)/(\d+)')
CONNECT_LINK_RE = re.compile(r'steam://connect/((?:\d{1,3}\.){3}\d{1,3}:\d{1,5})')
INVALID_SERVER_ADDRS = {'', '0.0.0.0:0'}

LOBBY_USER_COOLDOWN = 30      # секунд между /create_lobby и /invite у одного пользователя
LOBBY_CACHE_TTL = 15          # секунд кэша ответа Steam API (защита от спама командами)
_lobby_cooldowns: Dict[int, float] = {}
_lobby_cache: Dict[int, tuple] = {}

# Публичный базовый URL бота (нужен для кнопки "Join Lobby": Discord не принимает steam:// в link-кнопках).
# На Render подставляется автоматически через RENDER_EXTERNAL_URL.
PUBLIC_BASE_URL = (os.getenv('PUBLIC_BASE_URL') or os.getenv('RENDER_EXTERNAL_URL') or '').rstrip('/')


def parse_lobby_link(link: str) -> dict | None:
    """Разбирает steam://joinlobby/APPID/LOBBYID/STEAMID или steam://connect/IP:PORT."""
    link = (link or '').strip()

    m = LOBBY_LINK_RE.fullmatch(link)
    if m:
        return {
            'kind': 'lobby',
            'appid': int(m.group(1)),
            'lobby_id': m.group(2),
            'steam_id': m.group(3),
            'full_link': link,
        }

    m = CONNECT_LINK_RE.fullmatch(link)
    if m:
        return {'kind': 'connect', 'address': m.group(1), 'full_link': link}

    return None


def web_join_url(lobby: dict) -> str | None:
    """HTTPS-ссылка на страницу-редирект бота, которая откроет steam:// (для link-кнопки Discord)."""
    if not PUBLIC_BASE_URL:
        return None
    if lobby.get('kind') == 'lobby':
        return f"{PUBLIC_BASE_URL}/join/{lobby['appid']}/{lobby['lobby_id']}/{lobby['steam_id']}"
    if lobby.get('kind') == 'connect':
        return f"{PUBLIC_BASE_URL}/connect/{lobby['address']}"
    return None


_steamid_cache: Dict[int, str] = {}


def _lobby_from_player(player: dict) -> dict:
    """Строит результат лобби из записи GetPlayerSummaries (общая логика для команд и автослежения)."""
    if player.get('communityvisibilitystate') != 3:
        return {'error': 'profile_private'}

    if 'gameid' not in player:
        # Тот же ответ, если "Game details" скрыты в настройках приватности
        return {'error': 'not_in_game'}

    steamid = str(player['steamid'])
    appid = int(player['gameid'])
    game_name = player.get('gameextrainfo') or 'Unknown Game'
    lobby_sid = str(player.get('lobbysteamid') or '0')
    server_addr = player.get('gameserverip') or ''

    if lobby_sid != '0':
        return {
            'kind': 'lobby',
            'appid': appid,
            'lobby_id': lobby_sid,
            'steam_id': steamid,
            'full_link': f'steam://joinlobby/{appid}/{lobby_sid}/{steamid}',
            'game_name': game_name,
        }
    if server_addr not in INVALID_SERVER_ADDRS and CONNECT_LINK_RE.fullmatch(f'steam://connect/{server_addr}'):
        return {
            'kind': 'connect',
            'appid': appid,
            'address': server_addr,
            'full_link': f'steam://connect/{server_addr}',
            'game_name': game_name,
        }
    return {'error': 'game_no_lobby', 'game_name': game_name, 'appid': appid}


async def get_steamid_for_user(discord_id: int) -> str | None:
    """SteamID64 привязанного профиля (кэшируется, чтобы не дёргать ResolveVanityURL каждый раз)."""
    if discord_id in _steamid_cache:
        return _steamid_cache[discord_id]
    profile = await get_profile(discord_id)
    if not profile:
        return None
    ident = parse_steam_url(profile['steam_url'])
    if not ident:
        return None
    steamid = await resolve_steamid(ident)
    if steamid:
        _steamid_cache[discord_id] = steamid
    return steamid


async def fetch_player_summaries(steamids: List[str]) -> Dict[str, dict]:
    """GetPlayerSummaries пачками по 100 steamid. Возвращает {steamid: player}."""
    result: Dict[str, dict] = {}
    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for k in range(0, len(steamids), 100):
            chunk = steamids[k:k + 100]
            async with session.get(
                'https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/',
                params={'key': STEAM_API_KEY, 'steamids': ','.join(chunk)},
            ) as resp:
                if resp.status != 200:
                    raise aiohttp.ClientError(f'Steam API status {resp.status}')
                data = await resp.json()
            for p in data.get('response', {}).get('players', []):
                result[str(p['steamid'])] = p
    return result


async def get_lobby_from_profile(discord_id: int) -> dict:
    """
    Автоматически получает ссылку на лобби/сервер текущей игры пользователя через Steam Web API.

    GetPlayerSummaries возвращает:
      * lobbysteamid  - ID лобби, в котором сидит игрок (если игра его публикует);
      * gameserverip  - ip:port сервера, на котором играет игрок.
    """
    now = time.monotonic()
    cached = _lobby_cache.get(discord_id)
    if cached and now - cached[0] < LOBBY_CACHE_TTL:
        return cached[1]

    profile = await get_profile(discord_id)
    if not profile:
        return {'error': 'no_profile'}
    if not parse_steam_url(profile['steam_url']):
        return {'error': 'invalid_url'}

    try:
        steamid = await get_steamid_for_user(discord_id)
        if not steamid:
            return {'error': 'invalid_steamid'}
        players = await fetch_player_summaries([steamid])
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        print(f"Steam API error while fetching lobby: {e}")
        return {'error': 'api_error'}

    player = players.get(steamid)
    if not player:
        return {'error': 'player_not_found'}

    result = _lobby_from_player(player)
    if 'error' not in result:
        _lobby_cache[discord_id] = (now, result)  # ошибки не кэшируем: лобби могли только что создать
    return result

async def set_server_lang(guild_id: int, lang: str):
    server_langs[guild_id] = lang
    async with db_pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO server_settings (guild_id, language)
            VALUES ($1, $2)
            ON CONFLICT (guild_id) DO UPDATE SET language = $2
        ''', guild_id, lang)

# === Steam Discount API Functions ===
STORE_HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; SteamDiscordBot/1.0)', 'Accept-Language': 'en-US,en;q=0.9'}
STORE_PARAMS = {'cc': 'us', 'l': 'english'}
ALLOWED_PROMO_TYPES = {'game', 'dlc'}   # демо, саундтреки, видео и т.п. не интересуют
DISCOUNT_CHECK_INTERVAL_MIN = 30        # раньше было 6 часов - короткие акции пропускались
MAX_DETAIL_CHECKS = 80                  # потолок запросов appdetails за один проход
SEARCH_PAGE_SIZE = 100
SEARCH_MAX_PAGES = 3
UNKNOWN_END_DEDUP_DAYS = 7              # сколько помнить игру, если Steam не сказал, когда акция кончится


async def _get_json(session: aiohttp.ClientSession, url: str, params: dict | None = None, retries: int = 2):
    """GET с повторами при 429/5xx и сетевых сбоях. Возвращает JSON или None."""
    for attempt in range(retries + 1):
        try:
            async with session.get(url, params=params) as resp:
                if resp.status == 200:
                    return await resp.json(content_type=None)
                if resp.status in (429, 500, 502, 503, 504):
                    await asyncio.sleep(2 * (attempt + 1))
                    continue
                print(f"HTTP {resp.status} for {url}")
                return None
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            print(f"Request error for {url}: {e}")
            await asyncio.sleep(1 + attempt)
    return None


def _is_free_promo_item(item: dict) -> bool:
    """Элемент из featured/featuredcategories: цена сейчас 0, хотя раньше была больше."""
    if item.get('discount_percent') == 100:
        return True
    return item.get('final_price') == 0 and (item.get('original_price') or 0) > 0


async def get_featured_candidates(session: aiohttp.ClientSession) -> set:
    """appid кандидатов из витрины Steam. Проверяем только то, что уже выглядит как 100% скидка."""
    candidates = set()
    featured = await _get_json(session, 'https://store.steampowered.com/api/featured/', STORE_PARAMS)
    categories = await _get_json(session, 'https://store.steampowered.com/api/featuredcategories/', STORE_PARAMS)

    items = list((featured or {}).get('specials', {}).get('items', []))
    for cat in ('specials', 'top_sellers', 'new_releases', 'coming_soon'):
        items.extend(((categories or {}).get(cat) or {}).get('items', []))

    for item in items:
        if item.get('id') and _is_free_promo_item(item):
            candidates.add(int(item['id']))
    return candidates


async def search_free_promo_candidates(session: aiohttp.ClientSession) -> set:
    """Поиск магазина: игры со скидкой, у которых итоговая цена - Free. Самый полный источник."""
    candidates = set()
    for page in range(SEARCH_MAX_PAGES):
        data = await _get_json(session, 'https://store.steampowered.com/search/results/', {
            **STORE_PARAMS,
            'query': '',
            'start': page * SEARCH_PAGE_SIZE,
            'count': SEARCH_PAGE_SIZE,
            'specials': 1,
            'maxprice': 'free',
            'infinite': 1,
        })
        if not data:
            break

        soup = BeautifulSoup(data.get('results_html', ''), 'html.parser')
        found_on_page = 0
        for row in soup.select('a[data-ds-appid]'):
            found_on_page += 1
            pct = row.select_one('.discount_pct')
            if not pct or '-100%' not in pct.get_text():
                continue
            # У бандлов data-ds-appid содержит список через запятую - отдельные игры не трогаем
            raw = (row.get('data-ds-appid') or '').strip()
            if raw.isdigit():
                candidates.add(int(raw))

        total = int(data.get('total_count') or 0)
        if found_on_page == 0 or (page + 1) * SEARCH_PAGE_SIZE >= total:
            break
    return candidates


async def get_app_details(session: aiohttp.ClientSession, appid: int) -> dict:
    data = await _get_json(session, 'https://store.steampowered.com/api/appdetails',
                           {**STORE_PARAMS, 'appids': appid})
    entry = (data or {}).get(str(appid)) or {}
    return entry.get('data', {}) if entry.get('success') else {}


async def get_promo_end_times(session: aiohttp.ClientSession, appids: List[int]) -> Dict[int, int]:
    """
    Время окончания акции (unix) одним запросом через IStoreBrowseService.
    Best-effort: если Steam поменяет формат ответа, просто вернём пустой словарь.
    """
    if not appids:
        return {}
    payload = {
        'ids': [{'appid': a} for a in appids],
        'context': {'language': 'english', 'country_code': 'US'},
        'data_request': {},
    }
    data = await _get_json(session, 'https://api.steampowered.com/IStoreBrowseService/GetItems/v1',
                           {'input_json': json.dumps(payload)})
    result: Dict[int, int] = {}
    try:
        for item in (data or {}).get('response', {}).get('store_items', []):
            option = item.get('best_purchase_option') or {}
            for disc in option.get('active_discounts') or []:
                end = disc.get('discount_end_date')
                if end:
                    result[int(item['appid'])] = int(end)
    except (KeyError, TypeError, ValueError) as e:
        print(f"Unexpected GetItems format: {e}")
    return result


async def check_free_promotions() -> List[Dict]:
    """Находит игры/DLC, которые прямо сейчас раздают бесплатно (скидка 100%, раньше платные)."""
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout, headers=STORE_HEADERS) as session:
        featured, searched = await asyncio.gather(
            get_featured_candidates(session),
            search_free_promo_candidates(session),
        )
        candidates = sorted(featured | searched)[:MAX_DETAIL_CHECKS]
        print(f"Discount check: {len(featured)} from featured, {len(searched)} from search, "
              f"verifying {len(candidates)}")

        sem = asyncio.Semaphore(3)  # appdetails быстро режет по лимиту

        async def verify(appid: int):
            async with sem:
                details = await get_app_details(session, appid)
                await asyncio.sleep(0.5)
                return appid, details

        checked = await asyncio.gather(*(verify(a) for a in candidates))

        free_games: List[Dict] = []
        for appid, details in checked:
            price = details.get('price_overview') or {}
            initial = price.get('initial', 0)
            final = price.get('final', 0)
            if not details or initial <= 0:
                continue  # нет цены или постоянно free-to-play
            if details.get('type') not in ALLOWED_PROMO_TYPES:
                continue
            if price.get('discount_percent') != 100 and final != 0:
                continue
            free_games.append({
                'appid': appid,
                'name': details.get('name', 'Unknown'),
                'type': details.get('type', 'game'),
                'original_price': initial / 100,
                'header_image': details.get('header_image', ''),
                'short_description': details.get('short_description', ''),
                'url': f"https://store.steampowered.com/app/{appid}",
                'promo_end': None,
            })

        if free_games:
            ends = await get_promo_end_times(session, [g['appid'] for g in free_games])
            for g in free_games:
                g['promo_end'] = ends.get(g['appid'])

    print(f"✓ Free promotions found: {len(free_games)}")
    return free_games


def build_discount_embed(game: Dict) -> Embed:
    parts = [
        f"**[{game['name']}]({game['url']})**\n",
        f"💵 Regular Price: **${game['original_price']:.2f}**",
        "✨ Now: **FREE**\n",
    ]
    promo_end = game.get('promo_end')
    if promo_end:
        parts.append(f"⏰ **Offer ends:** <t:{promo_end}:F> (<t:{promo_end}:R>)")
    else:
        parts.append("⏰ **Limited Time Offer - Claim it now!**")

    desc = (game.get('short_description') or '').strip()
    if desc:
        parts.append("\n" + (desc[:200] + '...' if len(desc) > 200 else desc))

    title = "🎉 FREE TO KEEP - 100% OFF! [STEAM]" + (" • DLC" if game.get('type') == 'dlc' else "")
    embed = Embed(title=title, description="\n".join(parts), color=0x1b2838)
    if game.get('header_image'):
        embed.set_image(url=game['header_image'])
    embed.set_thumbnail(url="https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/Steam_icon_logo.svg/512px-Steam_icon_logo.svg.png")
    embed.set_footer(text="Steam 100% Discount Alert • Click title to claim!")
    embed.timestamp = utcnow()
    return embed


async def get_discount_channel():
    if DISCOUNT_CHANNEL_ID <= 0:
        return None
    ch = bot.get_channel(DISCOUNT_CHANNEL_ID)
    if ch:
        return ch
    try:
        return await bot.fetch_channel(DISCOUNT_CHANNEL_ID)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        return None


async def run_discount_check(ch=None) -> tuple:
    """Один проход: ищем раздачи и (если задан канал) публикуем новые. Возвращает (найдено, отправлено)."""
    free_games = await check_free_promotions()
    if not free_games or ch is None:
        return free_games, 0

    async with db_pool.acquire() as conn:
        # Забываем давно закончившиеся акции, чтобы игра, раздаваемая повторно, снова попала в оповещения
        await conn.execute("DELETE FROM sent_sales WHERE discount_end < (NOW() AT TIME ZONE 'UTC') - interval '1 day'")
        existing = {r['game_link'] for r in await conn.fetch('SELECT game_link FROM sent_sales')}

    sent = 0
    for game in free_games:
        if game['url'] in existing:
            continue
        try:
            await ch.send(embed=build_discount_embed(game))
        except (discord.Forbidden, discord.HTTPException) as e:
            print(f"Error sending discount alert for {game['name']}: {e}")
            continue  # не записываем в sent_sales - попробуем в следующий проход

        end_ts = float(game['promo_end']) if game.get('promo_end') else None
        async with db_pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO sent_sales (game_link, discount_end)
                VALUES ($1, COALESCE(
                    to_timestamp($2::double precision) AT TIME ZONE 'UTC',
                    (NOW() AT TIME ZONE 'UTC') + make_interval(days => $3::int)
                ))
                ON CONFLICT (game_link) DO UPDATE SET discount_end = EXCLUDED.discount_end
            ''', game['url'], end_ts, UNKNOWN_END_DEDUP_DAYS)
        sent += 1
        print(f"✓ Sent alert for: {game['name']}")
        await asyncio.sleep(2)

    return free_games, sent

# === Views and UI Components ===
class LanguageView(ui.View):
    def __init__(self, guild_id: int):
        super().__init__(timeout=600)
        self.guild_id = guild_id

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        
        try:
            if hasattr(self, 'message') and self.message:
                embed = discord.Embed(
                    title="⏰ Timeout",
                    description="Language selection expired. Use `/set_language` to change it later.",
                    color=0x95a5a6
                )
                await self.message.edit(embed=embed, view=self)
        except:
            pass

    @ui.button(label='🇬🇧 English', style=discord.ButtonStyle.secondary)
    async def english(self, interaction: discord.Interaction, button: ui.Button):
        await set_server_lang(self.guild_id, 'en')
        await interaction.response.send_message(TEXTS['en']['lang_set'], ephemeral=True)
        self.stop()

    @ui.button(label='🇷🇺 Русский', style=discord.ButtonStyle.secondary)
    async def russian(self, interaction: discord.Interaction, button: ui.Button):
        await set_server_lang(self.guild_id, 'ru')
        await interaction.response.send_message(TEXTS['ru']['lang_set'], ephemeral=True)
        self.stop()

    @ui.button(label='🇺🇦 Українська', style=discord.ButtonStyle.secondary)
    async def ukrainian(self, interaction: discord.Interaction, button: ui.Button):
        await set_server_lang(self.guild_id, 'ua')
        await interaction.response.send_message(TEXTS['ua']['lang_set'], ephemeral=True)
        self.stop()

class ConfirmView(ui.View):
    def __init__(self, user_id: int, steam_url: str, profile_name: str, discord_name: str, guild_id: int):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.steam_url = steam_url
        self.profile_name = profile_name
        self.discord_name = discord_name
        self.guild_id = guild_id
        
        self.children[0].label = t(guild_id, 'yes')
        self.children[1].label = t(guild_id, 'no')

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        
        try:
            if hasattr(self, 'message') and self.message:
                embed = discord.Embed(
                    title="⏰ " + t(self.guild_id, 'timeout_expired'),
                    description=t(self.guild_id, 'confirmation_expired') + ". Please use `/link_steam` again.",
                    color=0x95a5a6
                )
                await self.message.edit(embed=embed, view=self)
        except:
            pass

    @ui.button(label='Yes', style=discord.ButtonStyle.green)
    async def confirm(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message(t(self.guild_id, 'not_your_request'), ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        
        await save_profile(self.user_id, self.steam_url)
        
        ident = parse_steam_url(self.steam_url)
        steamid = await resolve_steamid(ident) if ident else None
        games = await fetch_owned_games(steamid) if steamid else {}
        await save_games(self.user_id, games)

        role = await ensure_verified_role(interaction.guild)
        member = interaction.guild.get_member(self.user_id)
        if role and member:
            try:
                await member.add_roles(role)
            except discord.Forbidden:
                pass

        success_embed = Embed(
            title="✅ " + t(self.guild_id, 'profile_linked'),
            description=(
                f"**Steam Profile:** `{self.profile_name}`\n"
                f"**Discord:** `{self.discord_name}`\n\n"
                f"🎮 **Games synced:** `{len(games)}`\n"
                f"🎖️ **Role assigned:** `{role.name if role else 'N/A'}`"
            ),
            color=0x00ff00
        )
        success_embed.add_field(
            name=t(self.guild_id, 'next_steps'),
            value=t(self.guild_id, 'next_steps_text'),
            inline=False
        )
        success_embed.set_footer(text=t(self.guild_id, 'profile_linked'))
        success_embed.timestamp = utcnow()
        
        await interaction.followup.send(embed=success_embed, ephemeral=True)
        self.stop()

    @ui.button(label='No', style=discord.ButtonStyle.red)
    async def reject(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message(t(self.guild_id, 'not_your_request'), ephemeral=True)
        await interaction.response.send_message(t(self.guild_id, 'link_cancelled'), ephemeral=True)
        self.stop()

class GamesView(ui.View):
    def __init__(self, ctx_user: discord.Member, initial_users: List[discord.Member], guild_id: int):
        super().__init__(timeout=900)
        self.ctx_user = ctx_user
        self.users = initial_users[:6]
        self.pages: List[Embed] = []
        self.page_idx = 0
        self.message = None
        self.guild_id = guild_id
        self.show_hours = False
        self.sort_mode = 'name'
        self.creation_time = utcnow()
        
        self.update_buttons()

    def _get_game_icon_url(self, appid: int, icon_hash: str = '') -> str:
        if icon_hash:
            return f"https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/{appid}/{icon_hash}.jpg"
        return f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/capsule_sm_120.jpg"
    
    def _get_game_store_url(self, appid: int) -> str:
        return f"https://store.steampowered.com/app/{appid}"

    def update_buttons(self):
        self.clear_items()
        
        prev_btn = ui.Button(
            label="◀️",
            style=discord.ButtonStyle.secondary,
            disabled=(self.page_idx == 0 or len(self.pages) <= 1),
            custom_id="prev"
        )
        prev_btn.callback = self.prev_page_callback
        self.add_item(prev_btn)
        
        hours_btn = ui.Button(
            label="⏱️ Hours" if not self.show_hours else "⏱️ Hide",
            style=discord.ButtonStyle.primary if self.show_hours else discord.ButtonStyle.secondary,
            custom_id="toggle_hours"
        )
        hours_btn.callback = self.toggle_hours_callback
        self.add_item(hours_btn)
        
        sort_label = {
            'name': '🔤 A-Z',
            'total_hours': '📊 Total',
            'your_hours': '⭐ Yours'
        }
        sort_btn = ui.Button(
            label=sort_label[self.sort_mode],
            style=discord.ButtonStyle.secondary,
            custom_id="sort"
        )
        sort_btn.callback = self.cycle_sort_callback
        self.add_item(sort_btn)
        
        next_btn = ui.Button(
            label="▶️",
            style=discord.ButtonStyle.secondary,
            disabled=(self.page_idx >= len(self.pages) - 1 or len(self.pages) <= 1),
            custom_id="next"
        )
        next_btn.callback = self.next_page_callback
        self.add_item(next_btn)

    async def prev_page_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.ctx_user.id:
            return await interaction.response.send_message(t(self.guild_id, 'not_your_request'), ephemeral=True)
        
        if self.page_idx > 0:
            self.page_idx -= 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.pages[self.page_idx], view=self)

    async def next_page_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.ctx_user.id:
            return await interaction.response.send_message(t(self.guild_id, 'not_your_request'), ephemeral=True)
        
        if self.page_idx < len(self.pages) - 1:
            self.page_idx += 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.pages[self.page_idx], view=self)

    async def toggle_hours_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.ctx_user.id:
            return await interaction.response.send_message(t(self.guild_id, 'not_your_request'), ephemeral=True)
        
        self.show_hours = not self.show_hours
        self.update_buttons()
        await self._build_pages()
        await interaction.response.edit_message(embed=self.pages[self.page_idx], view=self)

    async def cycle_sort_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.ctx_user.id:
            return await interaction.response.send_message(t(self.guild_id, 'not_your_request'), ephemeral=True)
        
        sort_cycle = ['name', 'total_hours', 'your_hours']
        current_idx = sort_cycle.index(self.sort_mode)
        self.sort_mode = sort_cycle[(current_idx + 1) % len(sort_cycle)]
        
        self.page_idx = 0
        self.update_buttons()
        await self._build_pages()
        await interaction.response.edit_message(embed=self.pages[self.page_idx], view=self)

    async def on_timeout(self):
        """Удаляет сообщение после истечения 15 минут"""
        try:
            if self.message:
                await self.message.delete()
                
                if self.message.id in PAGINATION_VIEWS:
                    del PAGINATION_VIEWS[self.message.id]
                    
                print(f"✓ Deleted expired games view message {self.message.id}")
        except discord.NotFound:
            print(f"Message {self.message.id} already deleted")
        except Exception as e:
            print(f"Error deleting expired message: {e}")

    async def _build_pages(self):
        data = await get_all_games()
        sets = [set(data.get(u.id, {})) for u in self.users]
        common = set.intersection(*sets) if sets else set()
        
        if self.sort_mode == 'name':
            sorted_list = sorted(common, key=lambda a: data[self.ctx_user.id][a]['name'].lower())
        elif self.sort_mode == 'total_hours':
            sorted_list = sorted(
                common,
                key=lambda a: sum(data[u.id].get(a, {}).get('hrs', 0) for u in self.users),
                reverse=True
            )
        else:
            sorted_list = sorted(
                common,
                key=lambda a: data[self.ctx_user.id].get(a, {}).get('hrs', 0),
                reverse=True
            )
        
        self.pages.clear()
        per_page = 10
        total = len(sorted_list)
        
        for i in range(0, max(total, 1), per_page):
            chunk = sorted_list[i:i+per_page]
            
            if chunk:
                game_lines = []
                for idx, appid in enumerate(chunk, 1):
                    game_data = data[self.ctx_user.id][appid]
                    game_name = game_data['name']
                    icon_hash = game_data.get('icon', '')
                    game_url = self._get_game_store_url(appid)
                    
                    game_link = f"`{idx}.` [{game_name}]({game_url})"
                    
                    if self.show_hours:
                        hours_info = []
                        for u in self.users:
                            hrs = data[u.id].get(appid, {}).get('hrs', 0)
                            hours_info.append(f"**{u.display_name}**: {hrs}h")
                        
                        game_lines.append(f"{game_link}\n     └ {' • '.join(hours_info)}")
                    else:
                        game_lines.append(game_link)
                
                description = "\n".join(game_lines)
                
                emb = Embed(
                    title=f"📚 {t(self.guild_id, 'common_games_title', count=total)}",
                    description=description,
                    color=0x171a21
                )
                
                if chunk:
                    first_game_data = data[self.ctx_user.id][chunk[0]]
                    first_icon_hash = first_game_data.get('icon', '')
                    if first_icon_hash:
                        large_icon = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{chunk[0]}/header.jpg"
                        emb.set_thumbnail(url=large_icon)
                
                participants_text = " • ".join(f"**{u.display_name}**" for u in self.users)
                emb.add_field(
                    name=f"👥 {t(self.guild_id, 'participants')}",
                    value=participants_text,
                    inline=False
                )
                
                if self.sort_mode == 'name':
                    sort_text = t(self.guild_id, 'sort_alphabetical')
                elif self.sort_mode == 'total_hours':
                    sort_text = t(self.guild_id, 'sort_total_hours')
                else:
                    sort_text = t(self.guild_id, 'sort_your_hours', user=self.ctx_user.display_name)
                
                emb.add_field(
                    name="📋 Sorting",
                    value=sort_text,
                    inline=True
                )
                
                hours_status = t(self.guild_id, 'hours_visible') if self.show_hours else t(self.guild_id, 'hours_hidden')
                emb.add_field(
                    name="⏱️ Playtime",
                    value=hours_status,
                    inline=True
                )
                
                page_num = len(self.pages) + 1
                total_pages = max((total - 1) // per_page + 1, 1)
                
                elapsed = (utcnow() - self.creation_time).total_seconds()
                remaining_minutes = max(0, int((900 - elapsed) / 60))
                
                emb.set_footer(
                    text=f"{t(self.guild_id, 'page', current=page_num, total=total_pages)} • Expires in {remaining_minutes}min",
                )
                emb.timestamp = utcnow()
                
            else:
                emb = Embed(
                    title=f"📚 {t(self.guild_id, 'common_games_title', count=0)}",
                    description=f"😢 {t(self.guild_id, 'no_common_games')}\n\n*Try linking more games or playing together!*",
                    color=0x5c7e8b
                )
            
            self.pages.append(emb)

    async def render(self, interaction: discord.Interaction):
        await self._build_pages()
        
        if not self.pages:
            return await interaction.response.send_message(t(self.guild_id, 'no_common_games'), ephemeral=True)

        self.update_buttons()
        await interaction.response.send_message(embed=self.pages[0], view=self)
        self.message = await interaction.original_response()
        
        PAGINATION_VIEWS[self.message.id] = self

class LobbyJoinView(ui.View):
    """Кнопки под объявлением о лобби: Join (через HTTPS-редирект), Copy Link, Help."""

    def __init__(self, lobby: dict, guild_id: int, timeout: int = 900):
        super().__init__(timeout=timeout)
        self.lobby = lobby
        self.lobby_link = lobby['full_link']
        self.guild_id = guild_id
        self.message: discord.Message | None = None

        # Discord не принимает steam:// в link-кнопках, поэтому ведём через HTTPS-страницу бота
        web_url = web_join_url(lobby)
        if web_url:
            self.add_item(ui.Button(
                label=t(guild_id, 'join_button'),
                style=discord.ButtonStyle.link,
                url=web_url,
            ))

        copy_button = ui.Button(
            label=t(guild_id, 'lobby_copy_btn'),
            style=discord.ButtonStyle.secondary,
            emoji="📋",
        )
        copy_button.callback = self.copy_link_callback
        self.add_item(copy_button)

        help_button = ui.Button(
            label=t(guild_id, 'lobby_help_btn'),
            style=discord.ButtonStyle.secondary,
            emoji="❓",
        )
        help_button.callback = self.help_callback
        self.add_item(help_button)

    async def copy_link_callback(self, interaction: discord.Interaction):
        gid = interaction.guild_id or self.guild_id
        await interaction.response.send_message(
            t(gid, 'lobby_copy_msg', link=self.lobby_link),
            ephemeral=True,
        )

    async def help_callback(self, interaction: discord.Interaction):
        gid = interaction.guild_id or self.guild_id
        embed = Embed(title=t(gid, 'lobby_help_title'), color=0x0099ff)
        embed.add_field(name=t(gid, 'lobby_help_pc_name'), value=t(gid, 'lobby_help_pc_value'), inline=False)
        embed.add_field(name=t(gid, 'lobby_help_mobile_name'), value=t(gid, 'lobby_help_mobile_value'), inline=False)
        embed.add_field(name=t(gid, 'lobby_help_trouble_name'), value=t(gid, 'lobby_help_trouble_value'), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True

        if self.message:
            try:
                embeds = self.message.embeds
                if embeds:
                    embed = embeds[0]
                    embed.color = 0x747f8d
                    embed.set_footer(
                        text=t(self.guild_id, 'lobby_expired'),
                        icon_url=embed.footer.icon_url,
                    )
                    await self.message.edit(embed=embed, view=self)
                else:
                    await self.message.edit(view=self)
            except discord.NotFound:
                pass
            except Exception as e:
                print(f"Error updating lobby message on timeout: {e}")


# === Game Autocomplete ===
async def game_autocomplete(
    interaction: discord.Interaction,
    current: str,
) -> List[app_commands.Choice[str]]:
    """Автозаполнение для поиска игр"""
    if not current:
        return []
    
    games = await search_games_by_user(interaction.user.id, current, 25)
    
    return [
        app_commands.Choice(name=game['game_name'][:100], value=game['game_name'])
        for game in games
    ]

# === Command Handlers ===
async def link_steam_handler(interaction: discord.Interaction, steam_url: str):
    await interaction.response.defer(ephemeral=True)
    gid = interaction.guild_id

    profile = await get_profile(interaction.user.id)
    
    if profile and profile['steam_url'] == steam_url:
        return await interaction.followup.send(t(gid, 'already_linked'), ephemeral=True)

    if profile and profile['last_bound']:
        if utcnow() - profile['last_bound'].replace(tzinfo=None) < timedelta(hours=BIND_TTL_HOURS):
            return await interaction.followup.send(t(gid, 'cooldown', hours=BIND_TTL_HOURS), ephemeral=True)

    if not STEAM_URL_REGEX.match(steam_url):
        return await interaction.followup.send(t(gid, 'invalid_url'), ephemeral=True)

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(steam_url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                if r.status != 200:
                    return await interaction.followup.send(t(gid, 'profile_unavailable'), ephemeral=True)
                html = await r.text()
        except:
            return await interaction.followup.send(t(gid, 'profile_unavailable'), ephemeral=True)

    name_m = re.search(r'<title>Steam Community :: (.*?)</title>', html)
    if not name_m:
        name_m = re.search(r'<span class="actual_persona_name">(.*?)</span>', html)
    if not name_m:
        name_m = re.search(r'"personaname":"(.*?)"', html)
    if not name_m:
        name_m = re.search(r'<meta property="og:title" content="(.*?)"', html)
    
    profile_name = name_m.group(1) if name_m else interaction.user.display_name
    profile_name = profile_name.replace('&quot;', '"').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
    discord_name = interaction.user.display_name
    
    avatar_m = re.search(r'<link rel="image_src" href="(.*?)"', html)
    avatar_url = avatar_m.group(1) if avatar_m else None
    
    ident = parse_steam_url(steam_url)
    steamid = await resolve_steamid(ident) if ident else None
    
    game_count = 0
    if steamid:
        preview_games = await fetch_owned_games(steamid)
        game_count = len(preview_games)
    
    embed = Embed(
        title="🔗 " + t(gid, 'confirm_link', name=profile_name, discord_name=discord_name),
        description=(
            f"**Steam Profile:** `{profile_name}`\n"
            f"**Discord User:** `{discord_name}`\n\n"
            f"🎮 **Games found:** `{game_count}`\n\n"
            f"*Confirm to link this profile to your Discord account*"
        ),
        color=0x1b2838
    )
    
    if avatar_url:
        embed.set_thumbnail(url=avatar_url)
    
    embed.add_field(
        name=t(gid, 'privacy_note'),
        value=t(gid, 'privacy_text'),
        inline=False
    )
    
    embed.set_footer(text=f"{t(gid, 'profile_info')}: {steam_url[:50]}...")
    embed.timestamp = utcnow()
    view = ConfirmView(interaction.user.id, steam_url, profile_name, discord_name, gid)
    msg = await interaction.followup.send(embed=embed, view=view, ephemeral=True)
    view.message = msg

async def unlink_steam_handler(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    gid = interaction.guild_id
    
    profile = await get_profile(interaction.user.id)
    if not profile:
        embed = Embed(
            title=t(gid, 'no_profile'),
            description=t(gid, 'no_profile_text'),
            color=0x95a5a6
        )
        return await interaction.followup.send(embed=embed, ephemeral=True)

    steam_url = profile['steam_url']
    await delete_profile(interaction.user.id)
    
    role = discord.utils.get(interaction.guild.roles, name=VERIFIED_ROLE)
    if role:
        try:
            await interaction.user.remove_roles(role)
        except:
            pass
    
    unlink_embed = Embed(
        title=t(gid, 'profile_unlinked_title'),
        description=(
            f"{t(gid, 'profile_unlinked_desc')}\n\n"
            f"**{t(gid, 'previous_profile')}:** `{steam_url[:50]}...`\n"
            f"{t(gid, 'games_removed')}: {t(gid, 'all_synced')}\n"
            f"{t(gid, 'role_removed')}: `{VERIFIED_ROLE}`"
        ),
        color=0xe74c3c
    )
    unlink_embed.add_field(
        name=t(gid, 'want_relink'),
        value=t(gid, 'relink_text'),
        inline=False
    )
    unlink_embed.set_footer(text="Steam Bot • Profile unlinked")
    unlink_embed.timestamp = utcnow()
    
    await interaction.followup.send(embed=unlink_embed, ephemeral=True)

async def find_teammates_handler(interaction: discord.Interaction, game: str):
    gid = interaction.guild_id
    
    if not await has_verified_role(interaction.user):
        return await interaction.response.send_message(t(gid, 'not_verified'), ephemeral=True)
    
    await interaction.response.defer(ephemeral=True)
    
    rows = await get_games_by_name(game)
    if not rows:
        return await interaction.followup.send(t(gid, 'no_players'), ephemeral=True)
    
    async with db_pool.acquire() as conn:
        game_info = await conn.fetchrow(
            'SELECT appid, icon_hash FROM games WHERE LOWER(game_name) = LOWER($1) LIMIT 1',
            game
        )
    
    appid = game_info['appid'] if game_info else None
    icon_hash = game_info['icon_hash'] if game_info else ''
    
    player_list = []
    for idx, row in enumerate(sorted(rows, key=lambda x: x['playtime'], reverse=True), 1):
        member = interaction.guild.get_member(row['discord_id'])
        if member:
            hrs = row['playtime']
            if hrs > 500:
                rank = "🏆"
            elif hrs > 200:
                rank = "💎"
            elif hrs > 100:
                rank = "⭐"
            elif hrs > 50:
                rank = "✨"
            elif hrs > 10:
                rank = "🎯"
            else:
                rank = "🆕"
            
            player_list.append(f"`#{idx}` {rank} {member.mention} **`{hrs}h`**")
    
    if appid:
        game_url = f"https://store.steampowered.com/app/{appid}"
        title = f"🔍 [**{game}**]({game_url})"
    else:
        title = f"🔍 **{game}**"
    
    embed = Embed(
        title="Find Teammates",
        description=f"{title}\n\n*{t(gid, 'found_players', count=len(player_list))}*\n\n" + "\n".join(player_list[:15]),
        color=0x171a21
    )
    
    if appid and icon_hash:
        header_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"
        embed.set_thumbnail(url=header_url)
    
    embed.add_field(
        name=t(gid, 'ranks'),
        value=t(gid, 'ranks_text'),
        inline=False
    )
    
    embed.set_footer(text=f"{t(gid, 'requested_by')} {interaction.user.display_name}", icon_url=interaction.user.display_avatar.url)
    embed.timestamp = utcnow()
    
    if len(player_list) > 15:
        embed.add_field(
            name=t(gid, 'note'),
            value=t(gid, 'showing_top', total=len(player_list)),
            inline=False
        )
    
    await interaction.followup.send(embed=embed, ephemeral=True)

async def common_games_handler(interaction: discord.Interaction, user: discord.Member):
    gid = interaction.guild_id
    
    if not await has_verified_role(interaction.user):
        return await interaction.response.send_message(t(gid, 'not_verified'), ephemeral=True)
    
    view = GamesView(interaction.user, [interaction.user, user], gid)
    await view.render(interaction)

def _lobby_error_text(gid: int, result: dict) -> str:
    """Единое сообщение об ошибке для всех ошибок get_lobby_from_profile."""
    error = result.get('error')
    if error == 'no_profile':
        return t(gid, 'not_verified')
    if error == 'profile_private':
        return t(gid, 'profile_private')
    if error == 'not_in_game':
        return t(gid, 'not_in_game')
    if error == 'game_no_lobby':
        return t(gid, 'game_no_lobby')
    if error in ('api_error', 'invalid_url', 'invalid_steamid', 'player_not_found'):
        return t(gid, 'lobby_api_error')
    return t(gid, 'no_lobby_found')


def _check_lobby_cooldown(user_id: int) -> int:
    """Возвращает сколько секунд осталось до следующего использования (0 - можно)."""
    now = time.monotonic()
    # Заодно чистим старые записи, чтобы словарь не рос бесконечно
    for uid in [u for u, ts in _lobby_cooldowns.items() if now - ts > LOBBY_USER_COOLDOWN]:
        _lobby_cooldowns.pop(uid, None)
    last = _lobby_cooldowns.get(user_id)
    if last is not None and now - last < LOBBY_USER_COOLDOWN:
        return int(LOBBY_USER_COOLDOWN - (now - last)) + 1
    return 0


async def _resolve_lobby(gid: int, user_id: int, manual_link: str | None) -> dict:
    """Лобби из ручной ссылки (если передана) либо из профиля Steam."""
    if manual_link:
        lobby = parse_lobby_link(manual_link)
        if not lobby:
            return {'error': 'invalid_link'}
        if lobby['kind'] == 'lobby':
            info = await get_game_info_by_appid(lobby['appid'])
            lobby['game_name'] = info['game_name'] if info and info['game_name'] else None
        else:
            lobby.setdefault('appid', 0)
            lobby['game_name'] = None
        return lobby
    return await get_lobby_from_profile(user_id)


async def _build_lobby_embed(gid: int, host: discord.abc.User, lobby: dict, *, invite: bool) -> Embed:
    appid = lobby.get('appid') or 0
    game_name = lobby.get('game_name') or 'Unknown Game'

    icon_hash = ''
    if appid:
        game_info = await get_game_info_by_appid(appid)
        if game_info:
            icon_hash = game_info['icon_hash'] or ''
            if game_info['game_name']:
                game_name = game_info['game_name']

    if invite:
        embed = Embed(
            title=t(gid, 'invite_title'),
            description=t(gid, 'invite_description', inviter=host.display_name, game=game_name),
            color=0x1b2838,
        )
        footer = t(gid, 'invitation_from')
    else:
        embed = Embed(
            title=t(gid, 'lobby_title'),
            description=t(gid, 'lobby_description', creator=host.display_name, game=game_name),
            color=0x00d4aa,
        )
        footer = t(gid, 'lobby_by')

    if appid:
        header_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"
        if invite:
            embed.set_thumbnail(url=header_url)
        else:
            embed.set_image(url=header_url)
            if icon_hash:
                embed.set_thumbnail(
                    url=f"https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/{appid}/{icon_hash}.jpg"
                )

    embed.add_field(
        name=t(gid, 'lobby_info_name'),
        value=t(gid, 'lobby_info_value', game=game_name, host=host.mention),
        inline=False,
    )
    embed.add_field(name=t(gid, 'lobby_how_to_join_name'), value=t(gid, 'lobby_how_to_join_value'), inline=False)
    # Ссылка без backticks, чтобы Discord сделал её кликабельной; копировать удобнее кнопкой Copy
    embed.add_field(name=t(gid, 'lobby_direct_link_name'), value=lobby['full_link'], inline=False)

    embed.set_footer(text=f"{footer} {host.display_name}", icon_url=host.display_avatar.url)
    embed.timestamp = utcnow()
    return embed


async def _prepare_lobby(interaction: discord.Interaction, manual_link: str | None):
    """Общая часть /create_lobby и /invite. Возвращает lobby или None (ответ пользователю уже отправлен)."""
    gid = interaction.guild_id

    remaining = _check_lobby_cooldown(interaction.user.id)
    if remaining:
        await interaction.response.send_message(t(gid, 'lobby_cooldown', seconds=remaining), ephemeral=True)
        return None

    await interaction.response.defer(ephemeral=True, thinking=True)

    lobby = await _resolve_lobby(gid, interaction.user.id, manual_link)

    if 'error' in lobby:
        if lobby['error'] == 'invalid_link':
            text = t(gid, 'invalid_lobby_link')
        else:
            text = _lobby_error_text(gid, lobby)
        await interaction.followup.send(text, ephemeral=True)
        return None

    _lobby_cooldowns[interaction.user.id] = time.monotonic()
    return lobby


async def create_lobby_handler(interaction: discord.Interaction, lobby_link: str | None = None):
    """Публичное объявление о лобби в канале."""
    gid = interaction.guild_id
    lobby = await _prepare_lobby(interaction, lobby_link)
    if not lobby:
        return

    embed = await _build_lobby_embed(gid, interaction.user, lobby, invite=False)
    view = LobbyJoinView(lobby, gid)

    try:
        view.message = await interaction.channel.send(
            embed=embed, view=view,
            allowed_mentions=discord.AllowedMentions.none(),  # упоминание хоста без пинга
        )
    except (discord.Forbidden, discord.HTTPException) as e:
        print(f"Failed to post lobby announcement: {e}")
        return await interaction.followup.send(t(gid, 'lobby_post_failed'), ephemeral=True)

    await interaction.followup.send(t(gid, 'lobby_created'), ephemeral=True)


async def invite_player_handler(interaction: discord.Interaction, user: discord.Member, lobby_link: str | None = None):
    """Личное приглашение в лобби через DM."""
    gid = interaction.guild_id

    if user.bot or user.id == interaction.user.id:
        return await interaction.response.send_message(t(gid, 'invite_invalid_target'), ephemeral=True)

    lobby = await _prepare_lobby(interaction, lobby_link)
    if not lobby:
        return

    embed = await _build_lobby_embed(gid, interaction.user, lobby, invite=True)
    view = LobbyJoinView(lobby, gid)

    try:
        view.message = await user.send(embed=embed, view=view)
    except discord.Forbidden:
        return await interaction.followup.send(t(gid, 'invite_dm_closed', user=user.mention), ephemeral=True)
    except discord.HTTPException as e:
        print(f"Failed to send invite DM: {e}")
        return await interaction.followup.send(t(gid, 'invite_dm_closed', user=user.mention), ephemeral=True)

    await interaction.followup.send(t(gid, 'invite_sent', user=user.mention), ephemeral=True)


# === Command Registration ===
async def register_commands_for_guild(guild: discord.Guild, lang: str):
    @app_commands.command(name=t(guild.id, 'cmd_link_steam'), description=t(guild.id, 'cmd_link_desc'))
    @app_commands.describe(steam_url=t(guild.id, 'cmd_link_param'))
    async def link_steam_cmd(interaction: discord.Interaction, steam_url: str):
        await link_steam_handler(interaction, steam_url)
    
    @app_commands.command(name=t(guild.id, 'cmd_unlink_steam'), description=t(guild.id, 'cmd_unlink_desc'))
    async def unlink_steam_cmd(interaction: discord.Interaction):
        await unlink_steam_handler(interaction)
    
    @app_commands.command(name=t(guild.id, 'cmd_find_teammates'), description=t(guild.id, 'cmd_find_desc'))
    @app_commands.describe(game=t(guild.id, 'cmd_find_param'))
    @app_commands.autocomplete(game=game_autocomplete)
    async def find_teammates_cmd(interaction: discord.Interaction, game: str):
        await find_teammates_handler(interaction, game)
    
    @app_commands.command(name=t(guild.id, 'cmd_common_games'), description=t(guild.id, 'cmd_common_desc'))
    @app_commands.describe(user=t(guild.id, 'cmd_common_param'))
    async def common_games_cmd(interaction: discord.Interaction, user: discord.Member):
        await common_games_handler(interaction, user)
    
    @app_commands.command(name=t(guild.id, 'cmd_invite_player'), description=t(guild.id, 'cmd_invite_desc'))
    @app_commands.describe(
        user=t(guild.id, 'cmd_invite_param_user'),
        lobby_link=t(guild.id, 'cmd_invite_param_lobby'),
    )
    async def invite_player_cmd(interaction: discord.Interaction, user: discord.Member, lobby_link: str | None = None):
        await invite_player_handler(interaction, user, lobby_link)
    
    @app_commands.command(name=t(guild.id, 'cmd_create_lobby'), description=t(guild.id, 'cmd_create_lobby_desc'))
    @app_commands.describe(lobby_link=t(guild.id, 'cmd_create_lobby_param'))
    async def create_lobby_cmd(interaction: discord.Interaction, lobby_link: str | None = None):
        await create_lobby_handler(interaction, lobby_link)
    
    bot.tree.add_command(link_steam_cmd, guild=guild)
    bot.tree.add_command(unlink_steam_cmd, guild=guild)
    bot.tree.add_command(find_teammates_cmd, guild=guild)
    bot.tree.add_command(common_games_cmd, guild=guild)
    bot.tree.add_command(invite_player_cmd, guild=guild)
    bot.tree.add_command(create_lobby_cmd, guild=guild)
    
    await bot.tree.sync(guild=guild)

# === Global Slash Commands (Register BEFORE on_ready) ===
@bot.tree.command(name='set_language', description='Set server language (Admin only)')
@app_commands.describe(language='Language / Язык')
@app_commands.choices(language=[
    app_commands.Choice(name='🇬🇧 English', value='en'),
    app_commands.Choice(name='🇷🇺 Русский', value='ru'),
    app_commands.Choice(name='🇺🇦 Українська', value='ua'),
])
@app_commands.default_permissions(administrator=True)
async def set_language(interaction: discord.Interaction, language: str):
    await set_server_lang(interaction.guild_id, language)
    await interaction.response.send_message(TEXTS[language]['lang_set'], ephemeral=True)
    
    bot.tree.clear_commands(guild=interaction.guild)
    await register_commands_for_guild(interaction.guild, language)
    await interaction.followup.send("✅ Commands updated to new language!", ephemeral=True)

@bot.tree.command(name='check_discounts', description='Check for 100% discounts now (Admin only)')
@app_commands.default_permissions(administrator=True)
async def check_discounts_command(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    try:
        ch = await get_discount_channel()
        found, sent = await run_discount_check(ch)

        if not found:
            return await interaction.followup.send("✅ Check complete - no 100% discount games right now.", ephemeral=True)

        games_list = "\n".join(f"• **{g['name']}** (${g['original_price']:.2f})" for g in found)
        tail = (f"📨 New alerts posted: {sent}" if ch else "ℹ️ DISCOUNT_CHANNEL_ID is not set - nothing was posted.")
        await interaction.followup.send(
            f"🎉 Found {len(found)} game(s) with 100% discount:\n\n{games_list}\n\n{tail}",
            ephemeral=True,
        )
    except Exception as e:
        await interaction.followup.send(f"❌ Error checking discounts: {e}", ephemeral=True)

# === Events ===
@bot.event
async def on_ready():
    global bot_ready
    print(f'Bot logged in as {bot.user}')
    
    try:
        await init_db()
        print("✓ Database initialized")
    except Exception as e:
        print(f"✗ Database init error: {e}")
        return
    
    print("Starting command sync...")
    try:
        # Синхронизируем глобальные команды
        print("Syncing global commands...")
        await bot.tree.sync()
        print("✓ Global commands synced")
        
        # Регистрируем команды для каждого сервера
        for guild in bot.guilds:
            lang = server_langs.get(guild.id, 'en')
            await register_commands_for_guild(guild, lang)
        
        print(f"✓ Commands synced for {len(bot.guilds)} guilds")
    except Exception as e:
        print(f"✗ Command sync error: {e}")
    
    print("Starting background tasks...")
    
    tasks_to_start = [
        ('daily_link_check', daily_link_check),
        ('discount_game_check', discount_game_check),
        ('cleanup_old_views', cleanup_old_views),
        ('epic_free_check', epic_free_check)
    ]
    
    for task_name, task in tasks_to_start:
        try:
            if not task.is_running():
                task.start()
                print(f"✓ {task_name} started")
        except Exception as e:
            print(f"✗ Error starting {task_name}: {e}")
    
    print(f"✓ Bot ready! Serving {len(bot.guilds)} guilds")
    bot_ready = True

@bot.event
async def on_guild_join(guild: discord.Guild):
    try:
        embed = Embed(
            title="🎮 Steam Bot",
            description="Thanks for adding me! Please choose the server language:\n\n"
                        "Спасибо за добавление! Выберите язык сервера:\n\n"
                        "Дякуємо за додавання! Оберіть мову сервера:",
            color=0x1a9fff
        )
        view = LanguageView(guild.id)
        msg = await guild.owner.send(embed=embed, view=view)
        view.message = msg
    except discord.Forbidden:
        pass

# === Background Tasks ===
@tasks.loop(time=dtime(0, 10))
async def daily_link_check():
    """Ежедневная синхронизация Steam библиотек"""
    async with db_pool.acquire() as conn:
        profiles = await conn.fetch('SELECT discord_id, steam_url FROM profiles')
    
    for p in profiles:
        ident = parse_steam_url(p['steam_url'])
        if not ident:
            continue
        steamid = await resolve_steamid(ident)
        if steamid:
            games = await fetch_owned_games(steamid)
            await save_games(p['discord_id'], games)
        await asyncio.sleep(1)

@tasks.loop(minutes=DISCOUNT_CHECK_INTERVAL_MIN)
async def discount_game_check():
    """Периодически проверяет Steam на игры со 100% скидкой и публикует новые."""
    ch = await get_discount_channel()
    if not ch:
        print("Discount channel is not configured or not accessible")
        return
    try:
        found, sent = await run_discount_check(ch)
        print(f"Discount check done: found {len(found)}, new alerts {sent}")
    except Exception as e:
        print(f"Error in discount_game_check: {e}")
        import traceback
        traceback.print_exc()


@discount_game_check.before_loop
async def _before_discount_game_check():
    await bot.wait_until_ready()

@tasks.loop(hours=1)
async def cleanup_old_views():
    """Очищает устаревшие views из кэша"""
    current_time = utcnow()
    to_remove = []
    
    for msg_id, view in PAGINATION_VIEWS.items():
        if hasattr(view, 'message') and view.message:
            try:
                if not view.is_finished():
                    continue
                to_remove.append(msg_id)
            except:
                to_remove.append(msg_id)
    
    for msg_id in to_remove:
        PAGINATION_VIEWS.pop(msg_id, None)
    
    if to_remove:
        print(f"Cleaned up {len(to_remove)} old pagination views")

# === Epic Games Free Games ===
EPIC_CHECK_INTERVAL_MIN = 60
EPIC_UNKNOWN_END_DEDUP_DAYS = 7
EPIC_PARAMS = {'locale': 'en-US', 'country': 'US', 'allowCountries': 'US'}


def _parse_epic_date(value: str | None) -> datetime | None:
    """ISO 8601 вида 2026-12-04T16:00:00.000Z -> aware datetime (UTC)."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _epic_game_url(game: dict) -> str:
    slug = game.get('productSlug')
    if not slug:
        for mappings in ((game.get('offerMappings') or []), ((game.get('catalogNs') or {}).get('mappings') or [])):
            if mappings and mappings[0].get('pageSlug'):
                slug = mappings[0]['pageSlug']
                break
    if not slug:
        return "https://store.epicgames.com/free-games"
    return f"https://store.epicgames.com/p/{slug.split('/')[0]}"


def parse_epic_free_games(data: dict, now: datetime | None = None) -> List[Dict]:
    """Выбирает игры, которые бесплатны прямо сейчас (скидка 100% и акция уже идёт)."""
    now = now or utcnow()
    elements = (((data or {}).get('data') or {}).get('Catalog') or {}).get('searchStore', {}).get('elements') or []
    games: List[Dict] = []

    for game in elements:
        title = game.get('title')
        if not title:
            continue

        total_price = (game.get('price') or {}).get('totalPrice') or {}
        if (total_price.get('originalPrice') or 0) <= 0:
            continue  # постоянно бесплатная игра или заглушка "Mystery Game"

        blocks = (game.get('promotions') or {}).get('promotionalOffers') or []
        for block in blocks:
            for offer in block.get('promotionalOffers') or []:
                # В Epic discountPercentage == 0 означает "скидка 100%", т.е. бесплатно
                if (offer.get('discountSetting') or {}).get('discountPercentage') != 0:
                    continue
                start = _parse_epic_date(offer.get('startDate'))
                end = _parse_epic_date(offer.get('endDate'))
                if (start and start > now) or (end and end < now):
                    continue

                image = next((img.get('url') for img in (game.get('keyImages') or [])
                              if img.get('type') in ('DieselStoreFrontWide', 'OfferImageWide', 'Thumbnail')), None)
                games.append({
                    'id': game.get('id') or title,
                    'title': title,
                    'url': _epic_game_url(game),
                    'original_price': ((total_price.get('fmtPrice') or {}).get('originalPrice')) or None,
                    'description': (game.get('description') or '').strip(),
                    'image': image,
                    'end': end,
                })
                break
            else:
                continue
            break
    return games


async def fetch_epic_free_games() -> List[Dict] | None:
    """None - если Epic не ответил (чтобы отличить сбой от «раздач нет»)."""
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout, headers=STORE_HEADERS) as session:
        data = await _get_json(session, EPIC_API_URL, EPIC_PARAMS)
    if data is None:
        return None
    return parse_epic_free_games(data)


def build_epic_embed(game: Dict) -> Embed:
    parts = [f"**[{game['title']}]({game['url']})**\n"]
    if game.get('original_price'):
        parts.append(f"💵 Regular Price: **{game['original_price']}**")
    parts.append("✨ Now: **FREE**\n")

    end = game.get('end')
    if end:
        ts = int(end.timestamp())
        parts.append(f"⏰ **Offer ends:** <t:{ts}:F> (<t:{ts}:R>)")
    else:
        parts.append("⏰ **Limited Time Offer - Claim it now!**")

    desc = game.get('description') or ''
    if desc:
        parts.append("\n" + (desc[:200] + '...' if len(desc) > 200 else desc))

    embed = Embed(title="🎁 FREE GAME [EPIC GAMES]", description="\n".join(parts), color=0x2a2a2a)
    if game.get('image'):
        embed.set_image(url=game['image'])
    embed.set_thumbnail(url="https://cdn2.unrealengine.com/epic-games-logo-400x400-400x400-8b940a8bab7a.png")
    embed.set_footer(text="Epic Games Store • Click title to claim!")
    embed.timestamp = utcnow()
    return embed


async def get_epic_channel():
    if EPIC_CHANNEL_ID <= 0:
        return None
    ch = bot.get_channel(EPIC_CHANNEL_ID)
    if ch:
        return ch
    try:
        return await bot.fetch_channel(EPIC_CHANNEL_ID)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        return None


async def run_epic_check(ch=None) -> tuple:
    """Один проход Epic: возвращает (найдено, отправлено). (None, 0) если Epic недоступен."""
    games = await fetch_epic_free_games()
    if games is None:
        print("Failed to fetch Epic API")
        return None, 0
    if not games or ch is None:
        return games, 0

    async with db_pool.acquire() as conn:
        # Забываем закончившиеся раздачи - если игру раздадут снова, оповестим ещё раз
        await conn.execute("DELETE FROM sent_epic WHERE offer_end < (NOW() AT TIME ZONE 'UTC') - interval '1 day'")
        existing = {r['game_title'] for r in await conn.fetch('SELECT game_title FROM sent_epic')}

    sent = 0
    for game in games:
        if game['title'] in existing:
            continue
        try:
            await ch.send(embed=build_epic_embed(game))
        except (discord.Forbidden, discord.HTTPException) as e:
            print(f"Error sending Epic message for {game['title']}: {e}")
            continue  # не записываем - повторим в следующий проход

        # В колонку TIMESTAMP (без часового пояса) нужно передавать naive-UTC datetime
        end = game['end'].astimezone(timezone.utc).replace(tzinfo=None) if game.get('end') \
            else utcnow().replace(tzinfo=None) + timedelta(days=EPIC_UNKNOWN_END_DEDUP_DAYS)
        async with db_pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO sent_epic (game_title, offer_end) VALUES ($1, $2)
                ON CONFLICT (game_title) DO UPDATE SET offer_end = EXCLUDED.offer_end
            ''', game['title'], end)
        sent += 1
        print(f"✓ Sent Epic alert for: {game['title']}")
        await asyncio.sleep(2)

    return games, sent


@tasks.loop(minutes=EPIC_CHECK_INTERVAL_MIN)
async def epic_free_check():
    """Проверяет бесплатные игры в Epic Games Store."""
    ch = await get_epic_channel()
    if not ch:
        print("Epic channel is not configured or not accessible")
        return
    try:
        found, sent = await run_epic_check(ch)
        print(f"Epic check done: found {len(found) if found is not None else 'n/a'}, new alerts {sent}")
    except Exception as e:
        print(f"Error in epic_free_check: {e}")
        import traceback
        traceback.print_exc()


@epic_free_check.before_loop
async def _before_epic_free_check():
    await bot.wait_until_ready()


@bot.tree.command(name='check_epic', description='Check Epic free games now (Admin only)')
@app_commands.default_permissions(administrator=True)
async def check_epic_command(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    try:
        ch = await get_epic_channel()
        found, sent = await run_epic_check(ch)
        if found is None:
            return await interaction.followup.send("❌ Epic Games API is not responding.", ephemeral=True)
        if not found:
            return await interaction.followup.send("✅ No free Epic games right now.", ephemeral=True)
        games_list = "\n".join(f"• **{g['title']}**" for g in found)
        tail = f"📨 New alerts posted: {sent}" if ch else "ℹ️ EPIC_CHANNEL_ID is not set - nothing was posted."
        await interaction.followup.send(f"🎁 Free on Epic ({len(found)}):\n\n{games_list}\n\n{tail}", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)


# === Start ===
if __name__ == '__main__':
    Thread(target=run_flask, daemon=True).start()
    bot.run(DISCORD_TOKEN)