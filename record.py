import discord
from discord.ext import commands
import pytz
import yaml
from pathlib import Path
from discord import Embed, Color
from datetime import datetime

# 模組名稱
MOD_NAME = "record" 
# 配置檔案路徑
CONFIG_PATH = Path(__file__).parent.parent / "config" / f"{MOD_NAME}_config.yml"

# 預設配置內容
# 當配置檔案不存在時，Bot 將使用此內容自動創建一個
# 注意：YAML 註解（# 開頭的文字）無法透過 Python 字典保留
DEFAULT_CONFIG_CONTENT = {
    "module_settings": {
        "time_zone": "Asia/Taipei", # 設定時區 (例如：Asia/Taipei) 參考 https://en.wikipedia.org/wiki/List_of_tz_database_time_zones
        "time_name": "Local Time"
    },
    "messages": {
        "join_message": "joined:",
        "leave_message": "left:",
        "start": "Voice logging is enabled, outputting to channel: {channel.mention}",
        "stop": "Voice logging has been disabled",
        "not_enabled": "Voice logging is not currently enabled for this server",
        "error_msg": "Please use `record on [#channel]` or `record off`"
    }
}

# 載入模組專屬配置的函式
class RecordCommands(commands.Cog):
    """
    Dynamic Voice Logging Module (Record Cog)
    Includes voice state listening and log channel setting command.
    """
    
    # 設置 Cog 名稱，用於在其他模組中調用
    # 建議與檔案名稱相關,並保持 PascalCase 命名法 (不含副檔名)
    __cog_name__ = "RecordCommands"
    
    # 載入配置的內部方法
    def __init__(self, bot):
        self.bot = bot # 所有 Cog 必須接收的 Bot 實例
        self._ensure_config_file() # 確保配置檔案存在
        # 載入模組專屬配置
        self.config = self._load_config()
        self.messages = self.config.get('messages', {})
        
        # 用於存儲每個伺服器的語音日誌頻道設定
        self.voice_log_channels = {} 
        
        # 放置模組特有的狀態變數 (例如：音樂隊列、AI 連線狀態等)
        self.is_service_ready = False


    def _ensure_config_file(self):
        """
        Ensures the module's dedicated config file exists, creating a default one if absent.
        """
        if not CONFIG_PATH.exists():
            # 確保 config 資料夾存在
            CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            
            try:
                # 寫入預設配置內容
                with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
                    # 保留字典順序並允許 Unicode 字元
                    yaml.dump(DEFAULT_CONFIG_CONTENT, f, allow_unicode=True, sort_keys=False) 
                print(f"[{self.__cog_name__} Mod] Successfully auto-created default config file: {CONFIG_PATH.name}")
            except Exception as e:
                print(f"[{self.__cog_name__} Mod ERROR] Could not create config file {CONFIG_PATH.name}! Error: {e.__class__.__name__}")

    def _load_config(self):
        """Reads the module's dedicated YAML config file."""
        try:
            # 讀取配置檔案
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
                return config_data if config_data is not None else {}
        except FileNotFoundError:
            print(f"[{self.__cog_name__} Mod ERROR] Config file for {MOD_NAME} not found: {CONFIG_PATH}! Using default values.")
            return {}
        except yaml.YAMLError as e:
            print(f"[{self.__cog_name__} Mod ERROR] {MOD_NAME} config file format error! Details: {e}. Using default values.")
            return {}
        
    # 事件監聽 (Listeners)
    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """Listens to and logs member entry/exit events in voice channels."""
        
        # 確保模組邏輯運行所需的 pytz 存在
        import pytz 
        from datetime import datetime
        
        time_zone = self.config.get('module_settings', {}).get('time_zone', 'Asia/Taipei') 
        # 取得時間名稱設定
        time_name = self.config.get('module_settings', {}).get('time_name', 'Local Time') 
        join_message = self.messages.get('join_message', 'joined:')
        leave_message = self.messages.get('leave_message', 'left:')
        
        # 設定時區
        tz = pytz.timezone(time_zone) 
        # 取得當前時間
        now = datetime.now(tz) 
        # 取得頻道 ID
        guild_id = member.guild.id 
        
        # 如果該伺服器未設定語音日誌頻道，則不進行任何操作
        if guild_id not in self.voice_log_channels: 
            return

        # 取得語音日誌頻道 ID
        channel_id = self.voice_log_channels[guild_id] 
        # 取得頻道對象
        log_channel = member.guild.get_channel(channel_id) 

        # 如果頻道不存在，則不進行任何操作
        if log_channel is None: 
            return

        now_time = now.strftime("%Y-%m-%d %H:%M:%S")
        
        # 建立嵌入訊息
        embed = None 

        if before.channel is None and after.channel is not None:
            # 加入語音頻道
            embed = Embed(
                title=f"--**{member.display_name}**-- {join_message} **{after.channel.name}**",
                color=Color.green() 
            )
            embed.set_footer(text=f"[{time_name}]: {now_time}") # 紅色

        elif before.channel is not None and after.channel is None:
            # 離開語音頻道
            embed = Embed(
                title=f"--**{member.display_name}**-- {leave_message} **{before.channel.name}**",
                color=Color.red() 
            )
            embed.set_footer(text=f"[{time_name}]: {now_time}") # 綠色

        elif before.channel != after.channel:
            # 轉換語音頻道
            embed = Embed(
                title=f"--**{member.display_name}**-- moved from: **{before.channel.name}** to: **{after.channel.name}**",
                color=Color.yellow()
            )
            embed.set_footer(text=f"[{time_name}]: {now_time}") # 黃色

        # 發送嵌入訊息到日誌頻道
        if embed:
            await log_channel.send(embed = embed)
    
    
    # 指令定義 (Commands)
    @commands.command(name="record", help="on/off <Text Channel> voice logging function")
    async def record(self, ctx, mode: str, channel: discord.TextChannel = None):
        """Enables/disables the voice logging feature"""
        # 取得伺服器 ID
        guild_id = ctx.guild.id 

        if mode.lower() == "on":     # 啟用語音紀錄
            # 如果沒有指定頻道，則使用當前頻道
            if channel is None: 
                channel = ctx.channel

            # 儲存頻道 ID 到字典中
            self.voice_log_channels[guild_id] = channel.id 
            start = self.messages.get('start', 'Voice logging is enabled, outputting to channel: {channel.mention}')
            await ctx.send(start.format(channel=channel))

        elif mode.lower() == "off": # 關閉語音紀錄
            # 檢查是否已經啟用語音紀錄
            if guild_id in self.voice_log_channels: 
                # 刪除伺服器的紀錄設定
                del self.voice_log_channels[guild_id] 
                stop = self.messages.get('stop', 'Voice logging has been disabled')
                await ctx.send(stop)
            else:
                not_enabled = self.messages.get('not_enabled', 'Voice logging is not currently enabled for this server')
                await ctx.send(not_enabled)
        else:
            error_msg = self.messages.get('error_msg', 'Please use `record on [#channel]` or `record off`')
            await ctx.send(error_msg)
            
# 入口點
async def setup(bot):
    """
    This function is executed when main.py calls bot.load_extension.
    """
    # 將 Cog 實例加入 Bot
    await bot.add_cog(RecordCommands(bot))