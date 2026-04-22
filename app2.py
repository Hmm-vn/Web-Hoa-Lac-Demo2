import streamlit as st
import sqlite3
import bcrypt
import os
from datetime import date

# KHU THỰC NGHIỆM K2 - HÒA LẠC
# Chạy bằng:
#   pip install streamlit bcrypt
#   streamlit run app.py

DB_PATH = "k2_hoalac.db"

# DATABASE

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_pw(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_pw(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            organization TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            role TEXT NOT NULL DEFAULT 'user'
                CHECK(role IN ('user','admin')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS areas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            location TEXT DEFAULT '',
            capacity REAL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'available'
                CHECK(status IN ('available','in_use','maintenance')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            area_id INTEGER NOT NULL,
            purpose TEXT NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            notes TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending','approved','rejected','finished')),
            admin_notes TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(area_id) REFERENCES areas(id)
        );
        """
    )

    # Seed khu vực
    area_count = c.execute("SELECT COUNT(*) FROM areas").fetchone()[0]

    if area_count == 0:
        sample_areas = [
            ("Nhà ươm cây giống", "Khu ươm cây giống", "Khu A", 200),
            ("Vườn thực nghiệm 1", "Trồng thử nghiệm lúa", "Khu B", 500),
            ("Vườn thực nghiệm 2", "Trồng thử nghiệm rau màu", "Khu B", 450),
            ("Vườn thực nghiệm 3", "Nghiên cứu cây ăn quả", "Khu C", 600),
            ("Vườn thực nghiệm 4", "Nghiên cứu đất và phân bón", "Khu C", 400),
            ("Vườn thực nghiệm 5", "Trồng cây dược liệu", "Khu D", 350),
            ("Nhà màng 1", "Trồng rau công nghệ cao", "Khu E", 300),
            ("Nhà màng 2", "Nghiên cứu thủy canh", "Khu E", 250),
        ]

        c.executemany(
            "INSERT INTO areas (name, description, location, capacity) VALUES (?, ?, ?, ?)",
            sample_areas,
        )

    # Tạo admin mặc định nếu chưa có
    admin_email = "admin@k2.vn"
    admin_exists = c.execute(
        "SELECT id FROM users WHERE email=?", (admin_email,)
    ).fetchone()

    if not admin_exists:
        admin_password = os.getenv("admin123", "ChangeMe123!")
        c.execute(
            "INSERT INTO users (email, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
            (
                admin_email,
                hash_pw(admin_password),
                "Quản trị viên",
                "admin",
            ),
        )

    conn.commit()
    conn.close()


# ============================================================
# AUTH
# ============================================================
def login(email, password):
    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE email=?", (email.strip(),)
    ).fetchone()
    conn.close()

    if user and verify_pw(password, user["password_hash"]):
        return dict(user)

    return None


def register_user(full_name, email, password, organization, phone):
    conn = get_db()

    try:
        conn.execute(
            """
            INSERT INTO users(full_name, email, password_hash, organization, phone)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                full_name.strip(),
                email.strip().lower(),
                hash_pw(password),
                organization.strip(),
                phone.strip(),
            ),
        )
        conn.commit()
        return True, "Đăng ký thành công. Hãy đăng nhập."

    except sqlite3.IntegrityError:
        return False, "Email đã tồn tại."

    finally:
        conn.close()


# ============================================================
# STREAMLIT CONFIG
# ============================================================
st.set_page_config(
    page_title="K2 Hòa Lạc",
    page_icon="🌱",
    layout="wide",
)

init_db()

STATUS_VI = {
    "available": "🟢 Sẵn sàng",
    "in_use": "🟡 Đang sử dụng",
    "maintenance": "🔴 Bảo trì",
}

REG_STATUS_VI = {
    "pending": "⏳ Chờ duyệt",
    "approved": "✅ Đã duyệt",
    "rejected": "❌ Từ chối",
    "finished": "🏁 Hoàn thành",
}

if "user" not in st.session_state:
    st.session_state.user = None


# ============================================================
# SIDEBAR AUTH
# ============================================================
def sidebar_login_register():
    st.sidebar.title("🌱 K2 Hòa Lạc")

    mode = st.sidebar.radio("", ["Đăng nhập", "Đăng ký"], horizontal=True)

    if mode == "Đăng nhập":
        with st.sidebar.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Mật khẩu", type="password")

            if st.form_submit_button("Đăng nhập", use_container_width=True):
                user = login(email, password)

                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.sidebar.error("Sai email hoặc mật khẩu")

    else:
        with st.sidebar.form("register_form"):
            full_name = st.text_input("Họ và tên")
            email = st.text_input("Email")
            password = st.text_input("Mật khẩu", type="password")
            organization = st.text_input("Tổ chức")
            phone = st.text_input("Số điện thoại")

            if st.form_submit_button("Đăng ký", use_container_width=True):
                if not full_name or not email or not password:
                    st.sidebar.warning("Vui lòng nhập đầy đủ thông tin bắt buộc")
                elif len(password) < 6:
                    st.sidebar.warning("Mật khẩu phải có ít nhất 6 ký tự")
                else:
                    ok, msg = register_user(
                        full_name,
                        email,
                        password,
                        organization,
                        phone,
                    )

                    if ok:
                        st.sidebar.success(msg)
                    else:
                        st.sidebar.error(msg)


# ============================================================
# SIDEBAR USER
# ============================================================
def sidebar_user():
    user = st.session_state.user

    st.sidebar.title("🌱 K2 Hòa Lạc")
    st.sidebar.write(f"👤 {user['full_name']}")
    st.sidebar.caption(user["email"])

    if user["role"] == "admin":
        st.sidebar.success("Quản trị viên")

    if st.sidebar.button("Đăng xuất", use_container_width=True):
        st.session_state.user = None
        st.rerun()


# ============================================================
# PAGES
# ============================================================
def page_home():
    st.title("🌱 Khu Thực Nghiệm K2 - Hòa Lạc")
    st.write("Hệ thống đăng ký sử dụng các khu vực thực nghiệm nông nghiệp")

    conn = get_db()
    areas = conn.execute("SELECT * FROM areas ORDER BY name").fetchall()
    conn.close()

    total = len(areas)
    available = sum(a["status"] == "available" for a in areas)
    in_use = sum(a["status"] == "in_use" for a in areas)

    c1, c2, c3 = st.columns(3)
    c1.metric("Tổng khu vực", total)
    c2.metric("Sẵn sàng", available)
    c3.metric("Đang sử dụng", in_use)

    st.subheader("Danh sách khu vực")

    cols = st.columns(2)

    for i, area in enumerate(areas):
        with cols[i % 2]:
            with st.container(border=True):
                st.subheader(area["name"])
                st.write(area["description"])
                st.caption(f"📍 {area['location']}")
                st.caption(f"📐 {area['capacity']} m²")
                st.write(STATUS_VI[area["status"]])


def page_areas():
    
    st.title("📍 Danh sách khu vực")

    conn = get_db()
    areas = conn.execute("SELECT * FROM areas ORDER BY name").fetchall()
    conn.close()

    for area in areas:
        with st.expander(f"{area['name']} - {STATUS_VI[area['status']]}"):
            st.write(f"**Mô tả:** {area['description']}")
            st.write(f"**Vị trí:** {area['location']}")
            st.write(f"**Diện tích:** {area['capacity']} m²")

def page_map():
    st.title("🗺️ Sơ đồ khu vực K2 - Hòa Lạc")

    st.write("Sơ đồ bố trí các khu thực nghiệm")

    image_path = "map_k2.png"

    if os.path.exists(image_path):
        st.image(
            image_path,
            caption="Sơ đồ tổng thể khu thực nghiệm K2",
            use_container_width=True
        )

        st.markdown("""
### Chú thích
- Khu A: Nhà ươm cây giống
- Khu B: Vườn thực nghiệm 1, 2
- Khu C: Vườn thực nghiệm 3, 4
- Khu D: Vườn thực nghiệm 5
- Khu E: Nhà màng 1, 2
""")
    else:
        st.error(
            "Không tìm thấy file map_k2.png. "
            "Hãy đặt file ảnh vào cùng thư mục với app.py"
        )

def page_booking():
    st.title("📋 Đăng ký sử dụng khu vực")

    user = st.session_state.user
    conn = get_db()

    areas = conn.execute(
        "SELECT * FROM areas WHERE status='available' ORDER BY name"
    ).fetchall()

    area_options = {a["name"]: a["id"] for a in areas}

    with st.form("booking_form"):
        if not area_options:
            st.warning("Không còn khu vực nào sẵn sàng")
            st.form_submit_button("Gửi", disabled=True)

        else:
            selected_name = st.selectbox("Chọn khu vực", list(area_options.keys()))
            purpose = st.text_input("Mục đích sử dụng")

            col1, col2 = st.columns(2)
            start_date = col1.date_input("Ngày bắt đầu", value=date.today())
            end_date = col2.date_input(
                "Ngày kết thúc",
                value=start_date,
                min_value=start_date,
            )

            notes = st.text_area("Ghi chú")

            submitted = st.form_submit_button(
                "Gửi đăng ký",
                use_container_width=True,
            )

            if submitted:
                if not purpose.strip():
                    st.error("Vui lòng nhập mục đích sử dụng")

                elif end_date < start_date:
                    st.error("Ngày kết thúc không hợp lệ")

                else:
                    area_id = area_options[selected_name]

                    conflict = conn.execute(
                        """
                        SELECT id FROM registrations
                        WHERE area_id = ?
                          AND status IN ('pending','approved')
                          AND NOT (
                                end_date < ?
                                OR start_date > ?
                          )
                        """,
                        (area_id, str(start_date), str(end_date)),
                    ).fetchone()

                    if conflict:
                        st.error(
                            "Khu vực này đã được đăng ký trong khoảng thời gian đã chọn"
                        )
                    else:
                        conn.execute(
                            """
                            INSERT INTO registrations(
                                user_id, area_id, purpose,
                                start_date, end_date, notes
                            )
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                user["id"],
                                area_id,
                                purpose.strip(),
                                str(start_date),
                                str(end_date),
                                notes.strip(),
                            ),
                        )
                        conn.commit()
                        conn.close()

                        st.success("Đăng ký thành công. Yêu cầu đang chờ duyệt")
                        st.rerun()

    st.divider()
    st.subheader("Lịch sử đăng ký")

    regs = conn.execute(
        """
        SELECT r.*, a.name AS area_name
        FROM registrations r
        JOIN areas a ON a.id = r.area_id
        WHERE r.user_id = ?
        ORDER BY r.created_at DESC
        """,
        (user["id"],),
    ).fetchall()

    conn.close()

    if not regs:
        st.info("Bạn chưa có đăng ký nào")

    for r in regs:
        with st.container(border=True):
            st.write(f"**{r['area_name']}**")
            st.write(f"Mục đích: {r['purpose']}")
            st.write(f"Thời gian: {r['start_date']} → {r['end_date']}")
            if r["notes"]:
                st.caption(f"Ghi chú: {r['notes']}")
            st.write(REG_STATUS_VI[r["status"]])


# ============================================================
# ADMIN
# ============================================================
def page_admin():
    st.title("🛡️ Quản trị hệ thống")

    conn = get_db()

    st.subheader("Quản lý trạng thái khu vực")

    areas = conn.execute("SELECT * FROM areas ORDER BY name").fetchall()

    status_options = ["available", "in_use", "maintenance"]

    for area in areas:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 2, 1])

            c1.write(
                f"**{area['name']}** | {area['location']} | {area['capacity']} m²"
            )

            selected_status = c2.selectbox(
                "Trạng thái",
                status_options,
                index=status_options.index(area["status"]),
                key=f"status_{area['id']}",
                format_func=lambda x: STATUS_VI[x],
            )

            if c3.button("Lưu", key=f"save_{area['id']}"):
                conn.execute(
                    "UPDATE areas SET status=? WHERE id=?",
                    (selected_status, area["id"]),
                )
                conn.commit()
                st.success("Đã cập nhật")
                st.rerun()

    st.divider()
    st.subheader("Duyệt đăng ký")

    regs = conn.execute(
        """
        SELECT r.*, u.full_name, u.email, a.name AS area_name
        FROM registrations r
        JOIN users u ON u.id = r.user_id
        JOIN areas a ON a.id = r.area_id
        ORDER BY r.created_at DESC
        """
    ).fetchall()

    pending_regs = [r for r in regs if r["status"] == "pending"]

    if not pending_regs:
        st.info("Không có yêu cầu chờ duyệt")

    for r in pending_regs:
        with st.container(border=True):
            st.write(f"**{r['full_name']}** - {r['email']}")
            st.write(f"Khu vực: {r['area_name']}")
            st.write(f"Mục đích: {r['purpose']}")
            st.write(f"Thời gian: {r['start_date']} → {r['end_date']}")

            col1, col2 = st.columns(2)

            if col1.button("✅ Duyệt", key=f"approve_{r['id']}"):
                conn.execute(
                    "UPDATE registrations SET status='approved' WHERE id=?",
                    (r["id"],),
                )

                conn.execute(
                    "UPDATE areas SET status='in_use' WHERE id=?",
                    (r["area_id"],),
                )

                conn.commit()
                st.success("Đã duyệt")
                st.rerun()

            if col2.button("❌ Từ chối", key=f"reject_{r['id']}"):
                conn.execute(
                    "UPDATE registrations SET status='rejected' WHERE id=?",
                    (r["id"],),
                )
                conn.commit()
                st.warning("Đã từ chối")
                st.rerun()

    st.divider()
    st.subheader("Lịch sử")

    for r in regs:
        if r["status"] != "pending":
            with st.container(border=True):
                st.write(
                    f"{REG_STATUS_VI[r['status']]} | {r['area_name']} | {r['full_name']}"
                )
                st.caption(f"{r['start_date']} → {r['end_date']}")

    conn.close()


# ============================================================
# MAIN
# ============================================================
if st.session_state.user is None:
    sidebar_login_register()
    page_home()

else:
    sidebar_user()

    pages = ["🏠 Trang chủ", "📍 Khu vực", "🗺️ Sơ đồ", "📋 Đăng ký"]
    if st.session_state.user["role"] == "admin":
        pages.append("🛡️ Quản trị")

    page = st.sidebar.radio("Điều hướng", pages)

    if page == "🏠 Trang chủ":
         page_home()

    elif page == "📍 Khu vực":
         page_areas()

    elif page == "🗺️ Sơ đồ":
         page_map()

    elif page == "📋 Đăng ký":
        page_booking()

    elif page == "🛡️ Quản trị":
        page_admin()
