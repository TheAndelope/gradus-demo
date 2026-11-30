"""Run with:  streamlit run app.py"""
import streamlit as st

from servo_ble import CENTER_DEG, MAX_DEG, NUM_SERVOS, ServoController


@st.cache_resource  # one controller, kept alive between Streamlit reruns
def get_controller():
    return ServoController()


controller = get_controller()


def send_slider(servo):
    try:
        controller.set_angle(servo, st.session_state[f"servo{servo}"])
    except Exception as error:
        st.error(f"Send failed: {error}")


def center_all():
    try:
        controller.set_angles([CENTER_DEG] * NUM_SERVOS)
    except Exception as error:
        st.error(f"Send failed: {error}")


def connect():
    try:
        with st.spinner("Searching for ESP32-Servos..."):
            controller.connect()
    except Exception as error:
        st.error(f"Could not connect: {error}")


def disconnect():
    try:
        controller.disconnect()
    except Exception as error:
        st.error(f"Could not disconnect: {error}")


st.title("4 Servo Control")

if controller.connected:
    st.success("Connected")
    st.button("Disconnect", on_click=disconnect)
else:
    st.info("Not connected")
    st.button("Connect Bluetooth", on_click=connect, type="primary")

for servo in range(1, NUM_SERVOS + 1):
    key = f"servo{servo}"
    st.session_state[key] = controller.angles[servo - 1]  # show the last sent angle
    st.slider(
        f"Servo {servo}",
        0,
        MAX_DEG,
        key=key,
        on_change=send_slider,
        args=(servo,),
        disabled=not controller.connected,
    )

st.button(f"Center all ({CENTER_DEG}°)", on_click=center_all, disabled=not controller.connected)