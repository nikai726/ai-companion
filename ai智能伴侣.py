import streamlit as st
import os
from openai import OpenAI, APIConnectionError
import datetime
import json

st.set_page_config(
    page_title="Ai智能伴侣",
    page_icon="🤠",
    layout="wide",
    #页边栏状态
    initial_sidebar_state="expanded",
)

# ===== 本地大模型（Ollama）配置 =====
# Ollama 默认监听 11434，并自带 OpenAI 兼容接口，因此 openai SDK 可直接复用
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")
# 名字必须和 ollama pull 的保持一致，可用 `ollama list` 查看
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "deepseek-r1:1.5b")
# 本地服务不校验密钥，但 OpenAI SDK 要求 api_key 非空，占位即可
client = OpenAI(api_key="ollama", base_url=OLLAMA_BASE_URL)

#保存会话函数
def save_session():
    #没有聊天记录就不写文件，避免用空数据覆盖掉已保存的会话
    if not st.session_state.messages:
        return
    # 保存当前会话信息
    session_data = {"nick_name": st.session_state.nick_name,
                    "character": st.session_state.character,
                    "current_session": st.session_state.current_session_state,
                    "messages": st.session_state.messages
                    }
    if not os.path.exists("sessions"):
        os.mkdir("sessions")

    # 时间里的 ":" 和空格在 Windows 文件名中非法，替换后才能落盘
    session_name = st.session_state.current_session_state.replace(":", "-").replace(" ", "_")
    # 将会话写入 json 文件，文件名用会话时间
    with open(f"sessions/{session_name}.json", "w", encoding="utf-8") as f:
        json.dump(session_data, f, ensure_ascii=False, indent=2)


#加载会话
def load_sessions():
    session_list=[]
    if os.path.exists("sessions"):
        file_list=os.listdir("sessions")
        for filename in file_list:
            if filename.endswith(".json"):
                session_list.append(filename[:-5])
    session_list.sort(reverse=True)
    return session_list
#加载指定会话
def load_session(session_name):
    try:
        if os.path.exists(f"sessions/{session_name}.json"):
            #读取文件
            with open(f"sessions/{session_name}.json", "r", encoding="utf-8") as f:
                session_data = json.load(f)
            st.session_state.nick_name = session_data["nick_name"]
            st.session_state.character = session_data["character"]
            st.session_state.current_session_state = session_data["current_session"]
            st.session_state.messages = session_data["messages"]
    except Exception as e:
        st.error(f"加载会话出错：{e}")

#删除指定会话
def del_session(session_name):
    if os.path.exists(f"sessions/{session_name}.json"):
        os.remove(f"sessions/{session_name}.json")
        if session_name == st.session_state.current_session_state.replace(":", "-").replace(" ", "_"):
            st.session_state.messages = []
            st.session_state.current_session_state = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    else:
        st.error("会话不存在")



#系统提示
system_prompt="""
你的名字是 %s，性格是 %s
用最简洁的语言回答
"""
#大标题
st.title("Ai智能伴侣")

#名称
if "nick_name" not in st.session_state:
    st.session_state.nick_name = "小妍"
#性格
if "character" not in st.session_state:
    st.session_state.character = "甜妹"
#会话标识，用于标识当前会话的时间
if "current_session_state" not in st.session_state:
    now=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.session_state.current_session_state = now

#初始化（提前到按钮之前，保证 save_session 读得到 messages）
if "messages" not in st.session_state:
    st.session_state.messages = []

# 把当前会话时间转成和文件名一致的格式：主界面展示、侧边栏按钮高亮比较都用它
current_session_name = st.session_state.current_session_state.replace(":", "-").replace(" ", "_")
#主界面显示当前会话名称
st.markdown(f"会话名称: {current_session_name}")

#侧边栏
st.sidebar.header("Ai控制面板")


if st.sidebar.button("开始对话",width="stretch"):
    #1.先把上一段对话保存到"旧"的会话文件
    save_session()
    #2.再开启新会话：键名必须是 current_session_state，原来写成 current_session 所以从未生效
    st.session_state.current_session_state = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.session_state.messages = []
    st.rerun()


st.sidebar.text("会话历史")
session_list=load_sessions()
for session in session_list:
    # st.sidebar.button(session,width="stretch",icon="📖")
    # st.sidebar.button(width="stretch", icon="")
    col1,col2=st.sidebar.columns([4,1])
    with col1:
        if col1.button(session,width="stretch",icon="📖",key=f"load_{session}",type="primary" if session==current_session_name else "secondary"):
            load_session(session)
            st.rerun()
    with col2:
        if col2.button("删除",width="stretch",icon="🗑️",key=f"delete_{session}"):
            del_session(session)
            st.rerun()

# 分割线
st.sidebar.divider()


st.sidebar.subheader("伴侣信息")
nick_name=st.sidebar.text_input("名称",placeholder="请输入名称",value=st.session_state.nick_name)
if nick_name:
    st.session_state.nick_name=nick_name

character = st.sidebar.text_area("性格",placeholder="请输入性格",value=st.session_state.character)
if character:
    st.session_state.character=character

for message in st.session_state.messages:
    if message["role"]=="user":
        st.chat_message("user").write(message["content"])
    elif message["role"]=="assistant":
        st.chat_message("assistant").write(message["content"])

prompt=st.chat_input("请输入你的问题")

if prompt:#非空即true
    st.chat_message("user").write(prompt)
    print(f"user提出的问题是：{prompt}")

    st.session_state.messages.append({"role": "user", "content": prompt})

    #日志
    print([
        {"role": "system", "content": system_prompt},
        *st.session_state.messages
    ])
#调用大模型
    try:
        response = client.chat.completions.create(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": system_prompt %(st.session_state.nick_name,st.session_state.character)},
                *st.session_state.messages
            ],
            # 本地模型名和 thinking 参数与云端不同，reasoning_effort/extra_body 已去掉
            stream=True,
        )
    except APIConnectionError:
        st.error(
            f"连不上本地模型服务：{OLLAMA_BASE_URL}\n\n"
            "请确认 Ollama 已启动（`ollama serve`），并且模型已下载：`ollama pull " + OLLAMA_MODEL + "`"
        )
        st.stop()

    #输出大模型结果（非流式）
    #print("大模型返回结果",response.choices[0].message.content)
    #st.chat_message("assistant").write(response.choices[0].message.content)

    #输出大模型结果（流式）
    response_message=st.empty()
    full_response=" "
    for chunk in response:
        #本地服务结束时可能返回不带 choices 的块，先判空避免 IndexError
        if chunk.choices and chunk.choices[0].delta.content is not None:
            content=chunk.choices[0].delta.content
            full_response+=content
            response_message.chat_message("assistant").write(full_response)


    # 保存大模型返回结果
    if full_response.strip():
        st.session_state.messages.append({"role": "assistant", "content": full_response})

        #每轮对话结束立刻写入 json，聊天记录才会被保存下来
        save_session()

