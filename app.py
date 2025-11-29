from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
import json
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*")

# 存储在线用户信息
online_users = {}

# 加载配置文件
def load_config():
    try:
        with open('config.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载配置文件失败: {e}")
        # 返回默认配置
        return {
            "servers": [
                {
                    "name": "本地服务器",
                    "host": "127.0.0.1",
                    "port": "5000"
                }
            ]
        }

config = load_config()

@app.route('/')
def index():
    return render_template('login.html', servers=config['servers'])

@app.route('/chat')
def chat():
    nickname = request.args.get('nickname')
    server = request.args.get('server')
    if not nickname:
        return render_template('login.html', servers=config['servers'])
    return render_template('chat.html', nickname=nickname)

@app.route('/api/validate_nickname', methods=['POST'])
def validate_nickname():
    data = request.get_json()
    nickname = data.get('nickname')
    if nickname in online_users.values():
        return jsonify({'valid': False, 'message': '该昵称已被使用'})
    return jsonify({'valid': True, 'message': '昵称可用'})

@socketio.on('connect')
def handle_connect():
    print('客户端已连接')

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    if sid in online_users:
        nickname = online_users[sid]
        del online_users[sid]
        # 通知其他用户有用户离开
        emit('user_left', {'nickname': nickname, 'users': list(online_users.values())}, broadcast=True)
        print(f"用户 {nickname} 已离开")

@socketio.on('join')
def handle_join(data):
    sid = request.sid
    nickname = data.get('nickname')
    
    # 检查昵称是否已被使用
    if nickname in online_users.values():
        emit('join_error', {'message': '该昵称已被使用'})
        return
    
    # 添加用户到在线列表
    online_users[sid] = nickname
    join_room('chat_room')
    
    # 发送欢迎消息给新用户
    emit('welcome', {
        'message': f'欢迎 {nickname} 加入聊天室！',
        'users': list(online_users.values())
    })
    
    # 通知其他用户有新用户加入
    emit('user_joined', {
        'nickname': nickname,
        'users': list(online_users.values())
    }, broadcast=True, include_self=False)
    
    print(f"用户 {nickname} 已加入聊天室")

@socketio.on('send_message')
def handle_message(data):
    sid = request.sid
    nickname = online_users.get(sid)
    message = data.get('message')
    timestamp = data.get('timestamp')
    
    # 处理特殊命令
    response = process_command(nickname, message)
    
    if response:
        # 发送命令响应
        emit('command_response', response, broadcast=True)
    else:
        # 发送普通消息
        emit('new_message', {
            'nickname': nickname,
            'message': message,
            'timestamp': timestamp
        }, broadcast=True)

def process_command(nickname, message):
    """处理特殊命令，如 @电影 和 @川小农"""
    if message.startswith('@电影'):
        # 提取URL
        parts = message.split(' ', 1)
        if len(parts) > 1 and parts[1].strip():
            original_url = parts[1].strip()
            # 使用jx.m3u8.tv解析服务
            parsed_url = f"https://jx.m3u8.tv/jiexi/?url={original_url}"
            return {
                'type': 'movie',
                'nickname': nickname,
                'url': parsed_url,
                'timestamp': None  # 前端会添加时间戳
            }
    elif message.startswith('@川小农'):
        # AI对话功能（暂时返回模拟响应）
        query = message[4:].strip() if len(message) > 4 else ''
        return {
            'type': 'ai_response',
            'nickname': '川小农',
            'message': f'您好，我是川小农AI助手。\n\n{query} 是个有趣的话题！\n\n（AI功能正在开发中...）',
            'timestamp': None  # 前端会添加时间戳
        }
    return None

if __name__ == '__main__':
    # 获取主机名和端口号
    host = os.environ.get('FLASK_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_PORT', 5000))
    print(f"服务器启动在 http://{host}:{port}")
    socketio.run(app, host=host, port=port, debug=True)