"""
基层渔业服务中心管理系统 - 云部署优化版
文件名: fisheries_system.py
运行方式: streamlit run fisheries_system.py
云部署: 支持 Streamlit Cloud 免费托管
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, Text, ForeignKey, Enum, JSON, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
import bcrypt
import os
import sys
import hashlib
import uuid

# ==================== 云部署配置 ====================

# 检测是否为云环境
IS_CLOUD = os.environ.get('STREAMLIT_SHARING', False) or 'streamlit.app' in os.environ.get('STREAMLIT_SERVER_ADDRESS', '')

# 云环境使用内存数据库，本地使用文件数据库
if IS_CLOUD:
    DATABASE_URL = "sqlite:///:memory:"
    st.info("?? 云部署模式 - 数据存储在内存中（重启后重置）")
else:
    DATABASE_URL = "sqlite:///fisheries_management.db"
    st.info("?? 本地模式 - 数据持久化存储")

# ==================== 数据库模型定义 ====================

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum('admin', 'safety_officer', 'fisherman', name='user_role'), default='fisherman')
    name = Column(String(100))
    contact = Column(String(50))
    created_at = Column(DateTime, default=datetime.now)
    
    def set_password(self, password):
        self.password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    def check_password(self, password):
        return bcrypt.checkpw(password.encode('utf-8'), self.password_hash.encode('utf-8'))


class Vessel(Base):
    __tablename__ = 'vessels'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    number = Column(String(50), unique=True, nullable=False)
    tonnage = Column(Float)
    power = Column(Float)
    build_date = Column(Date)
    owner_name = Column(String(100))
    owner_contact = Column(String(50))
    status = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class Certificate(Base):
    __tablename__ = 'certificates'
    id = Column(Integer, primary_key=True)
    vessel_id = Column(Integer, ForeignKey('vessels.id'))
    type = Column(String(100), nullable=False)
    issue_date = Column(Date)
    expiry_date = Column(Date)
    status = Column(Integer, default=1)
    application_status = Column(String(20), default='pending')
    applicant_name = Column(String(100))
    applicant_contact = Column(String(50))
    documents = Column(JSON)
    created_at = Column(DateTime, default=datetime.now)
    vessel = relationship("Vessel", backref="certificates")


class SafetyCheck(Base):
    __tablename__ = 'safety_checks'
    id = Column(Integer, primary_key=True)
    vessel_id = Column(Integer, ForeignKey('vessels.id'))
    inspector_id = Column(Integer, ForeignKey('users.id'))
    check_date = Column(Date, default=datetime.now().date())
    template_name = Column(String(100))
    result = Column(Text)
    images = Column(JSON)
    created_at = Column(DateTime, default=datetime.now)
    vessel = relationship("Vessel", backref="safety_checks")
    inspector = relationship("User", backref="safety_checks")


class Rectification(Base):
    __tablename__ = 'rectifications'
    id = Column(Integer, primary_key=True)
    check_id = Column(Integer, ForeignKey('safety_checks.id'))
    description = Column(Text, nullable=False)
    deadline = Column(Date)
    status = Column(Integer, default=0)
    result = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    safety_check = relationship("SafetyCheck", backref="rectification")


class Training(Base):
    __tablename__ = 'trainings'
    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    location = Column(String(200))
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    instructor = Column(String(100))
    description = Column(Text)
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.now)
    creator = relationship("User", backref="trainings")


class TrainingRegistration(Base):
    __tablename__ = 'training_registrations'
    id = Column(Integer, primary_key=True)
    training_id = Column(Integer, ForeignKey('trainings.id'))
    user_id = Column(Integer, ForeignKey('users.id'))
    status = Column(Integer, default=0)
    sign_in_time = Column(DateTime)
    created_at = Column(DateTime, default=datetime.now)
    training = relationship("Training", backref="registrations")
    user = relationship("User", backref="training_registrations")


class VesselGroup(Base):
    __tablename__ = 'vessel_groups'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    rule_description = Column(Text)
    created_at = Column(DateTime, default=datetime.now)


class GroupVessel(Base):
    __tablename__ = 'group_vessels'
    id = Column(Integer, primary_key=True)
    group_id = Column(Integer, ForeignKey('vessel_groups.id'))
    vessel_id = Column(Integer, ForeignKey('vessels.id'))
    group = relationship("VesselGroup", backref="group_vessels")
    vessel = relationship("Vessel", backref="group_vessels")

# ==================== 数据库管理器 ====================

class DatabaseManager:
    def __init__(self):
        self.engine = create_engine(DATABASE_URL, echo=False, future=True)
        self.Session = sessionmaker(bind=self.engine)
        self.init_database()
    
    def init_database(self):
        Base.metadata.create_all(self.engine)
        session = self.Session()
        try:
            admin = session.query(User).filter_by(username='admin').first()
            if not admin:
                admin_user = User(username='admin', role='admin', name='系统管理员')
                admin_user.set_password('admin123')
                session.add(admin_user)
                
                safety_officer = User(username='safety001', role='safety_officer', name='安全员张三', contact='13800138001')
                safety_officer.set_password('123456')
                session.add(safety_officer)
                
                fisherman = User(username='fisher001', role='fisherman', name='渔民李四', contact='13900139001')
                fisherman.set_password('123456')
                session.add(fisherman)
                
                session.commit()
                st.success("? 系统初始化完成，已创建默认账户")
        except Exception as e:
            st.error(f"?? 数据库初始化警告: {e}")
        finally:
            session.close()
    
    def get_session(self):
        return self.Session()
    
    def login(self, username, password):
        session = self.Session()
        try:
            user = session.query(User).filter_by(username=username).first()
            if user and user.check_password(password):
                st.session_state.user_id = user.id
                st.session_state.username = user.username
                st.session_state.role = user.role
                st.session_state.logged_in = True
                return True
            return False
        except Exception as e:
            st.error(f"登录错误: {e}")
            return False
        finally:
            session.close()
    
    def logout(self):
        for key in ['user_id', 'username', 'role', 'logged_in']:
            if key in st.session_state:
                del st.session_state[key]


# ==================== 页面函数 ====================

def show_login_page(db):
    st.markdown("""
    <style>
        .login-container {
            max-width: 400px;
            margin: 0 auto;
            padding: 2rem;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 20px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.1);
        }
        .login-title {
            text-align: center;
            color: white;
            font-size: 1.8rem;
            margin-bottom: 1.5rem;
        }
        .stTextInput > div > div > input {
            background-color: rgba(255,255,255,0.9);
            border-radius: 10px;
            padding: 0.75rem;
        }
        .stButton > button {
            width: 100%;
            background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
            color: white;
            border: none;
            padding: 0.75rem;
            border-radius: 10px;
            font-size: 1.1rem;
            font-weight: bold;
        }
    </style>
    """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        with st.container():
            st.markdown('<div class="login-container">', unsafe_allow_html=True)
            st.markdown('<div class="login-title">?? 渔业管理系统</div>', unsafe_allow_html=True)
            
            with st.form("login_form"):
                username = st.text_input("?? 用户名", placeholder="请输入用户名")
                password = st.text_input("?? 密码", type="password", placeholder="请输入密码")
                
                submitted = st.form_submit_button("登 录", use_container_width=True)
                
                if submitted:
                    if username and password:
                        if db.login(username, password):
                            st.success("? 登录成功！正在跳转...")
                            st.rerun()
                        else:
                            st.error("? 用户名或密码错误！")
                    else:
                        st.warning("?? 请输入用户名和密码")
            
            st.markdown("---")
            st.markdown("### ?? 测试账户")
            st.markdown("""
            | 角色 | 用户名 | 密码 |
            |------|--------|------|
            | ?? 管理员 | admin | admin123 |
            | ?? 安全员 | safety001 | 123456 |
            | ?? 渔民 | fisher001 | 123456 |
            """)
            
            st.markdown('</div>', unsafe_allow_html=True)


def show_header(user):
    st.markdown(f"""
    <style>
        .header {{
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            padding: 1rem 2rem;
            border-radius: 15px;
            margin-bottom: 1rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            color: white;
        }}
        .logo {{ font-size: 1.5rem; font-weight: bold; }}
        .user-info {{ text-align: right; }}
        .logout-btn {{
            background: #ff6b6b;
            color: white;
            border: none;
            padding: 0.5rem 1rem;
            border-radius: 8px;
            cursor: pointer;
            margin-top: 0.5rem;
        }}
    </style>
    <div class="header">
        <div class="logo">?? 基层渔业服务中心管理系统</div>
        <div class="user-info">
            <div>?? {user.name}</div>
            <div style="font-size: 0.9rem; opacity: 0.8;">{user.role}</div>
            <button class="logout-btn" onclick="window.location.reload()">?? 退出登录</button>
        </div>
    </div>
    """, unsafe_allow_html=True)


def show_dashboard(user, session):
    show_header(user)
    st.markdown("## ?? 首页仪表盘")
    
    total_vessels = session.query(Vessel).count()
    active_vessels = session.query(Vessel).filter_by(status=1).count()
    total_certificates = session.query(Certificate).count()
    expiring_soon = session.query(Certificate).filter(
        Certificate.expiry_date <= datetime.now().date() + timedelta(days=30),
        Certificate.expiry_date >= datetime.now().date()
    ).count()
    total_checks = session.query(SafetyCheck).count()
    pending_rectifications = session.query(Rectification).filter_by(status=0).count()
    total_trainings = session.query(Training).count()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1: st.metric("?? 渔船总数", total_vessels, f"活跃: {active_vessels}")
    with col2: st.metric("?? 即将到期证书", expiring_soon, "30天内")
    with col3: st.metric("?? 安全检查次数", total_checks)
    with col4: st.metric("?? 待整改隐患", pending_rectifications)
    
    st.markdown("---")
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### ?? 最近渔船档案")
        vessels = session.query(Vessel).order_by(Vessel.created_at.desc()).limit(5).all()
        if vessels:
            df = pd.DataFrame([{"船名": v.name, "船号": v.number, "吨位": f"{v.tonnage}吨" if v.tonnage else "-", "状态": "在用" if v.status == 1 else "停用"} for v in vessels])
            st.dataframe(df, use_container_width=True, hide_index=True)
    
    with col2:
        st.markdown("### ?? 即将到期证书")
        certificates = session.query(Certificate).filter(Certificate.expiry_date >= datetime.now().date(), Certificate.expiry_date <= datetime.now().date() + timedelta(days=60)).order_by(Certificate.expiry_date).limit(5).all()
        if certificates:
            df = pd.DataFrame([{"证件类型": c.type, "渔船": c.vessel.name if c.vessel else "-", "到期日期": c.expiry_date.strftime("%Y-%m-%d"), "剩余天数": (c.expiry_date - datetime.now().date()).days} for c in certificates])
            st.dataframe(df, use_container_width=True, hide_index=True)


def show_vessel_manage(user, session):
    show_header(user)
    st.markdown("## ?? 渔船档案管理")
    
    col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
    with col1: search_name = st.text_input("?? 搜索船名", placeholder="输入船名关键字")
    with col2: search_number = st.text_input("?? 搜索船号", placeholder="输入船号关键字")
    with col3: status_filter = st.selectbox("状态", ["全部", "在用", "停用"])
    with col4:
        if st.button("? 新增渔船", use_container_width=True, type="primary"):
            st.session_state.show_add_vessel = True
    
    st.markdown("---")
    query = session.query(Vessel)
    if search_name: query = query.filter(Vessel.name.contains(search_name))
    if search_number: query = query.filter(Vessel.number.contains(search_number))
    if status_filter == "在用": query = query.filter(Vessel.status == 1)
    elif status_filter == "停用": query = query.filter(Vessel.status == 0)
    vessels = query.order_by(Vessel.created_at.desc()).all()
    
    if vessels:
        df = pd.DataFrame([{"ID": v.id, "船名": v.name, "船号": v.number, "吨位(吨)": v.tonnage, "主机功率(HP)": v.power, "建造日期": v.build_date.strftime("%Y-%m-%d") if v.build_date else "-", "所有人": v.owner_name, "联系方式": v.owner_contact, "状态": "在用" if v.status == 1 else "停用", "创建时间": v.created_at.strftime("%Y-%m-%d %H:%M")} for v in vessels])
        st.dataframe(df, use_container_width=True, hide_index=True)
    
    if st.session_state.get('show_add_vessel', False):
        st.markdown("---")
        st.markdown("### ? 新增渔船")
        with st.form("add_vessel_form"):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("船名 *", placeholder="请输入船名")
                number = st.text_input("船号 *", placeholder="请输入船号")
                tonnage = st.number_input("吨位(吨)", min_value=0.0, step=0.1)
                power = st.number_input("主机功率(HP)", min_value=0.0, step=1.0)
            with col2:
                build_date = st.date_input("建造日期")
                owner_name = st.text_input("所有人姓名", placeholder="请输入所有人姓名")
                owner_contact = st.text_input("联系方式", placeholder="请输入联系方式")
                status = st.selectbox("状态", [1, 0], format_func=lambda x: "在用" if x == 1 else "停用")
            col1, col2, col3 = st.columns([1, 1, 1])
            with col1: submit = st.form_submit_button("? 保存", use_container_width=True)
            with col2: cancel = st.form_submit_button("? 取消", use_container_width=True)
            if submit:
                if name and number:
                    session.add(Vessel(name=name, number=number, tonnage=tonnage, power=power, build_date=build_date, owner_name=owner_name, owner_contact=owner_contact, status=status))
                    session.commit()
                    st.success("渔船信息保存成功！")
                    st.session_state.show_add_vessel = False
                    st.rerun()
                else: st.error("船名和船号为必填项！")
            if cancel: st.session_state.show_add_vessel = False; st.rerun()


def show_certificate_manage(user, session):
    show_header(user)
    st.markdown("## ?? 证书代办管理")
    
    tab1, tab2, tab3 = st.tabs(["?? 证书列表", "?? 申请证书", "?? 到期提醒"])
    
    with tab1:
        col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
        with col1: search_type = st.text_input("搜索证件类型", placeholder="输入证件类型关键字")
        with col2: vessel_filter = st.selectbox("筛选渔船", ["全部"] + [v.name for v in session.query(Vessel).all()])
        with col3: status_filter = st.selectbox("申请状态", ["全部", "待受理", "办理中", "已完成", "驳回"])
        with col4:
            if st.button("?? 刷新", use_container_width=True): st.rerun()
        
        st.markdown("---")
        query = session.query(Certificate).join(Vessel)
        if search_type: query = query.filter(Certificate.type.contains(search_type))
        if vessel_filter != "全部": query = query.filter(Vessel.name == vessel_filter)
        if status_filter != "全部":
            status_map = {"待受理": "pending", "办理中": "processing", "已完成": "completed", "驳回": "rejected"}
            query = query.filter(Certificate.application_status == status_map[status_filter])
        certificates = query.order_by(Certificate.created_at.desc()).all()
        
        if certificates:
            df = pd.DataFrame([{"ID": c.id, "证件类型": c.type, "渔船": c.vessel.name if c.vessel else "-", "申请人": c.applicant_name or "-", "申请状态": {"pending": "待受理", "processing": "办理中", "completed": "已完成", "rejected": "驳回"}.get(c.application_status, c.application_status), "发证日期": c.issue_date.strftime("%Y-%m-%d") if c.issue_date else "-", "到期日期": c.expiry_date.strftime("%Y-%m-%d") if c.expiry_date else "-", "剩余天数": (c.expiry_date - datetime.now().date()).days if c.expiry_date else "-", "创建时间": c.created_at.strftime("%Y-%m-%d %H:%M")} for c in certificates])
            st.dataframe(df, use_container_width=True, hide_index=True)
    
    with tab2:
        st.markdown("### ?? 申请新证书")
        if user.role == 'fisherman':
            user_vessels = session.query(Vessel).filter_by(owner_contact=user.contact).all() if user.contact else []
        else:
            user_vessels = session.query(Vessel).all()
        if not user_vessels: st.warning("您没有关联的渔船，请先到渔船档案中添加渔船信息。")
        else:
            with st.form("apply_certificate_form"):
                col1, col2 = st.columns(2)
                with col1:
                    vessel_id = st.selectbox("选择渔船 *", options=[(v.id, v.name) for v in user_vessels], format_func=lambda x: x[1])
                    cert_type = st.selectbox("证件类型 *", ["渔业捕捞许可证", "船舶检验合格证", "船舶登记证", "船舶国籍证书", "捕捞许可证年审"])
                    applicant_name = st.text_input("申请人姓名 *", value=user.name)
                    applicant_contact = st.text_input("申请人联系方式 *", value=user.contact or "")
                with col2:
                    issue_date = st.date_input("发证日期")
                    expiry_date = st.date_input("到期日期")
                    application_status = st.selectbox("申请状态", ["pending", "processing", "completed", "rejected"])
                submit = st.form_submit_button("?? 提交申请", use_container_width=True, type="primary")
                if submit:
                    if vessel_id and cert_type and applicant_name and applicant_contact:
                        session.add(Certificate(vessel_id=vessel_id[0], type=cert_type, applicant_name=applicant_name, applicant_contact=applicant_contact, issue_date=issue_date, expiry_date=expiry_date, application_status=application_status))
                        session.commit()
                        st.success("证书申请提交成功！")
                        st.rerun()
                    else: st.error("请填写所有必填项！")
    
    with tab3:
        st.markdown("### ?? 30天内即将到期的证书")
        expiring_certs = session.query(Certificate).filter(Certificate.expiry_date >= datetime.now().date(), Certificate.expiry_date <= datetime.now().date() + timedelta(days=30)).order_by(Certificate.expiry_date).all()
        if expiring_certs:
            df = pd.DataFrame([{"证件类型": c.type, "渔船": c.vessel.name if c.vessel else "-", "所有人": c.vessel.owner_name if c.vessel else "-", "到期日期": c.expiry_date.strftime("%Y-%m-%d"), "剩余天数": (c.expiry_date - datetime.now().date()).days} for c in expiring_certs])
            st.dataframe(df, use_container_width=True, hide_index=True)
            urgent_certs = [c for c in expiring_certs if (c.expiry_date - datetime.now().date()).days <= 7]
            if urgent_certs:
                st.markdown("---")
                st.markdown("?? **以下证书7天内即将到期，请尽快处理！**")
                for c in urgent_certs:
                    days_left = (c.expiry_date - datetime.now().date()).days
                    st.warning(f"?? {c.vessel.name} 的 {c.type} 还有 {days_left} 天到期！")
        else: st.info("暂无即将到期的证书")


def show_safety_check(user, session):
    show_header(user)
    st.markdown("## ?? 安全检查与隐患整改")
    
    tab1, tab2, tab3 = st.tabs(["?? 检查记录", "? 新建检查", "?? 隐患整改"])
    
    with tab1:
        col1, col2, col3 = st.columns([2, 2, 1])
        with col1: vessel_filter = st.selectbox("筛选渔船", ["全部"] + [v.name for v in session.query(Vessel).all()])
        with col2:
            date_from = st.date_input("开始日期", value=datetime.now().date() - timedelta(days=30))
            date_to = st.date_input("结束日期", value=datetime.now().date())
        with col3:
            if st.button("?? 刷新", use_container_width=True): st.rerun()
        
        st.markdown("---")
        query = session.query(SafetyCheck).join(Vessel).join(User, SafetyCheck.inspector_id == User.id)
        if vessel_filter != "全部": query = query.filter(Vessel.name == vessel_filter)
        query = query.filter(SafetyCheck.check_date >= date_from, SafetyCheck.check_date <= date_to)
        checks = query.order_by(SafetyCheck.check_date.desc()).all()
        
        if checks:
            df = pd.DataFrame([{"ID": c.id, "检查日期": c.check_date.strftime("%Y-%m-%d"), "渔船": c.vessel.name if c.vessel else "-", "检查员": c.inspector.name if c.inspector else "-", "检查结果": "正常" if not c.result else "发现问题", "创建时间": c.created_at.strftime("%Y-%m-%d %H:%M")} for c in checks])
            st.dataframe(df, use_container_width=True, hide_index=True)
    
    with tab2:
        st.markdown("### ? 新建安全检查")
        if user.role == 'fisherman':
            user_vessels = session.query(Vessel).filter_by(owner_contact=user.contact).all() if user.contact else []
        elif user.role == 'safety_officer':
            user_vessels = session.query(Vessel).all()
        else:
            user_vessels = session.query(Vessel).all()
        if not user_vessels: st.warning("没有可用的渔船数据")
        else:
            with st.form("new_safety_check_form"):
                col1, col2 = st.columns(2)
                with col1:
                    vessel_id = st.selectbox("选择渔船 *", options=[(v.id, v.name) for v in user_vessels], format_func=lambda x: x[1])
                    check_date = st.date_input("检查日期 *", value=datetime.now().date())
                    template_name = st.selectbox("检查模板", ["常规检查", "年度大检", "专项安全检查", "节前安全检查"])
                with col2:
                    result = st.text_area("检查结果描述", placeholder="请输入检查结果")
                submit = st.form_submit_button("?? 保存检查记录", use_container_width=True, type="primary")
                if submit:
                    if vessel_id:
                        new_check = SafetyCheck(vessel_id=vessel_id[0], inspector_id=user.id, check_date=check_date, template_name=template_name, result=result)
                        session.add(new_check)
                        session.flush()
                        if result and ("问题" in result or "隐患" in result):
                            session.add(Rectification(check_id=new_check.id, description=result, deadline=datetime.now().date() + timedelta(days=7), status=0))
                        session.commit()
                        st.success("检查记录保存成功！")
                        st.rerun()
                    else: st.error("请选择渔船！")
    
    with tab3:
        st.markdown("### ?? 隐患整改管理")
        pending_rects = session.query(Rectification).join(SafetyCheck).filter(Rectification.status == 0).order_by(Rectification.deadline).all()
        if pending_rects:
            st.markdown("#### ?? 待整改隐患")
            for rect in pending_rects:
                days_left = (rect.deadline - datetime.now().date()).days
                urgency_color = "??" if days_left <= 3 else "??" if days_left <= 7 else "??"
                with st.expander(f"{urgency_color} [{rect.id}] {rect.safety_check.vessel.name if rect.safety_check.vessel else '未知渔船'} - 截止日期: {rect.deadline.strftime('%Y-%m-%d')}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write(f"**隐患描述:** {rect.description}")
                        st.write(f"**发现日期:** {rect.safety_check.check_date.strftime('%Y-%m-%d')}")
                        st.write(f"**整改期限:** {rect.deadline.strftime('%Y-%m-%d')}")
                        st.write(f"**剩余天数:** {days_left} 天")
                    with col2:
                        if st.button(f"? 标记已整改", key=f"rect_{rect.id}"):
                            rect.status = 1
                            session.commit()
                            st.success("已标记为整改完成！")
                            st.rerun()
        else: st.info("暂无待整改的隐患")
        
        st.markdown("---")
        completed_rects = session.query(Rectification).filter(Rectification.status.in_([1, 2])).order_by(Rectification.created_at.desc()).limit(10).all()
        if completed_rects:
            st.markdown("#### ? 近期已整改记录")
            df = pd.DataFrame([{"ID": r.id, "渔船": r.safety_check.vessel.name if r.safety_check.vessel else "-", "隐患描述": r.description[:50] + "..." if len(r.description) > 50 else r.description, "整改状态": "已整改" if r.status == 1 else "已审核", "创建时间": r.created_at.strftime("%Y-%m-%d")} for r in completed_rects])
            st.dataframe(df, use_container_width=True, hide_index=True)


def show_training_manage(user, session):
    show_header(user)
    st.markdown("## ?? 培训管理")
    
    tab1, tab2, tab3 = st.tabs(["?? 培训列表", "? 发布培训", "?? 培训报名"])
    
    with tab1:
        st.markdown("### 培训列表")
        trainings = session.query(Training).order_by(Training.start_time.desc()).all()
        if trainings:
            training_data = []
            for t in trainings:
                registrations = session.query(TrainingRegistration).filter_by(training_id=t.id).count()
                approved_count = session.query(TrainingRegistration).filter_by(training_id=t.id, status=1).count()
                training_data.append({"ID": t.id, "培训主题": t.title, "地点": t.location, "开始时间": t.start_time.strftime("%Y-%m-%d %H:%M") if t.start_time else "-", "结束时间": t.end_time.strftime("%Y-%m-%d %H:%M") if t.end_time else "-", "讲师": t.instructor, "报名人数": f"{approved_count}/{registrations}", "创建时间": t.created_at.strftime("%Y-%m-%d")})
            df = pd.DataFrame(training_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
    
    with tab2:
        st.markdown("### ? 发布新培训")
        with st.form("new_training_form"):
            col1, col2 = st.columns(2)
            with col1:
                title = st.text_input("培训主题 *", placeholder="请输入培训主题")
                location = st.text_input("培训地点 *", placeholder="请输入培训地点")
                instructor = st.text_input("讲师 *", placeholder="请输入讲师姓名")
            with col2:
                start_time = st.datetime_input("开始时间 *", value=datetime.now())
                end_time = st.datetime_input("结束时间 *", value=datetime.now() + timedelta(hours=2))
                max_participants = st.number_input("最大参与人数", min_value=1, value=50)
            description = st.text_area("培训描述", placeholder="请输入培训内容描述")
            submit = st.form_submit_button("?? 发布培训", use_container_width=True, type="primary")
            if submit:
                if title and location and instructor and start_time and end_time:
                    session.add(Training(title=title, location=location, start_time=start_time, end_time=end_time, instructor=instructor, description=description, created_by=user.id))
                    session.commit()
                    st.success("培训发布成功！")
                    st.rerun()
                else: st.error("请填写所有必填项！")
    
    with tab3:
        st.markdown("### ?? 培训报名")
        available_trainings = session.query(Training).filter(Training.start_time > datetime.now()).order_by(Training.start_time).all()
        if not available_trainings: st.info("暂无可报名的培训")
        else:
            st.write("#### 可报名的培训")
            for training in available_trainings:
                registrations = session.query(TrainingRegistration).filter_by(training_id=training.id, status=1).count()
                max_part = training.max_participants or 999
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.write(f"**{training.title}**")
                    st.write(f"?? {training.start_time.strftime('%Y-%m-%d %H:%M')} | ?? {training.location} | ????? {training.instructor}")
                with col2: st.write(f"报名: {registrations}/{max_part}")
                with col3:
                    existing_reg = session.query(TrainingRegistration).filter_by(training_id=training.id, user_id=user.id).first()
                    if existing_reg:
                        if existing_reg.status == 1: st.success("已报名 ?")
                        elif existing_reg.status == 0: st.warning("待审核...")
                        else: st.error("已拒绝")
                    else:
                        if st.button(f"报名", key=f"reg_{training.id}"):
                            session.add(TrainingRegistration(training_id=training.id, user_id=user.id, status=0))
                            session.commit()
                            st.success("报名申请已提交，等待审核！")
                            st.rerun()
        st.markdown("---")
        my_registrations = session.query(TrainingRegistration).filter_by(user_id=user.id).order_by(TrainingRegistration.created_at.desc()).all()
        if my_registrations:
            st.write("#### 我的培训记录")
            reg_data = []
            for reg in my_registrations:
                training = session.query(Training).filter_by(id=reg.training_id).first()
                if training:
                    reg_data.append({"培训主题": training.title, "报名时间": reg.created_at.strftime("%Y-%m-%d"), "审核状态": "待审核" if reg.status == 0 else "已通过" if reg.status == 1 else "已拒绝", "签到时间": reg.sign_in_time.strftime("%Y-%m-%d %H:%M") if reg.sign_in_time else "-"})
            df = pd.DataFrame(reg_data)
            st.dataframe(df, use_container_width=True, hide_index=True)


def show_vessel_group(user, session):
    show_header(user)
    st.markdown("## ?? 渔船编组管理")
    
    tab1, tab2 = st.tabs(["?? 编组列表", "? 新建编组"])
    
    with tab1:
        st.markdown("### 渔船编组列表")
        groups = session.query(VesselGroup).order_by(VesselGroup.created_at.desc()).all()
        if groups:
            for group in groups:
                vessels = session.query(Vessel).join(GroupVessel).filter(GroupVessel.group_id == group.id).all()
                vessel_names = [v.name for v in vessels]
                with st.expander(f"?? {group.name} ({len(vessel_names)}艘渔船)"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write(f"**编组名称:** {group.name}")
                        st.write(f"**创建时间:** {group.created_at.strftime('%Y-%m-%d %H:%M')}")
                    with col2:
                        st.write(f"**规则说明:** {group.rule_description or '无'}")
                    st.write("**成员渔船:**")
                    if vessel_names:
                        for name in vessel_names: st.write(f"  ? {name}")
                    col1, col2, col3 = st.columns([1, 1, 1])
                    with col1:
                        if st.button(f"?? 编辑", key=f"edit_{group.id}"):
                            st.session_state.edit_group_id = group.id
                    with col2:
                        if st.button(f"??? 删除", key=f"del_{group.id}"):
                            session.query(GroupVessel).filter_by(group_id=group.id).delete()
                            session.delete(group)
                            session.commit()
                            st.success("编组已删除！")
                            st.rerun()
                    with col3:
                        if st.button(f"? 添加渔船", key=f"add_vessel_{group.id}"):
                            st.session_state.add_vessel_to_group = group.id
            if st.session_state.get('edit_group_id'):
                group = session.query(VesselGroup).filter_by(id=st.session_state.edit_group_id).first()
                if group:
                    st.markdown("---")
                    st.markdown(f"### ?? 编辑编组: {group.name}")
                    with st.form("edit_group_form"):
                        new_name = st.text_input("编组名称", value=group.name)
                        new_rule = st.text_area("规则说明", value=group.rule_description or "")
                        col1, col2 = st.columns(2)
                        with col1:
                            submit = st.form_submit_button("? 保存修改", use_container_width=True)
                        with col2:
                            cancel = st.form_submit_button("? 取消", use_container_width=True)
                        if submit:
                            group.name = new_name
                            group.rule_description = new_rule
                            session.commit()
                            st.success("编组信息已更新！")
                            del st.session_state.edit_group_id
                            st.rerun()
                        if cancel:
                            del st.session_state.edit_group_id
                            st.rerun()
            if st.session_state.get('add_vessel_to_group'):
                group_id = st.session_state.add_vessel_to_group
                group = session.query(VesselGroup).filter_by(id=group_id).first()
                if group:
                    st.markdown("---")
                    st.markdown(f"### ? 添加渔船到编组: {group.name}")
                    existing_vessels = session.query(Vessel.id).join(GroupVessel).filter(GroupVessel.group_id == group_id).all()
                    existing_ids = [v[0] for v in existing_vessels]
                    available_vessels = session.query(Vessel).filter(~Vessel.id.in_(existing_ids)).all()
                    if available_vessels:
                        vessel_options = {v.id: v.name for v in available_vessels}
                        selected_vessel_ids = st.multiselect("选择要添加的渔船", options=list(vessel_options.keys()), format_func=lambda x: vessel_options[x])
                        col1, col2 = st.columns(2)
                        with col1:
                            if st.button("? 确认添加", use_container_width=True):
                                for vessel_id in selected_vessel_ids:
                                    session.add(GroupVessel(group_id=group_id, vessel_id=vessel_id))
                                session.commit()
                                st.success(f"成功添加 {len(selected_vessel_ids)} 艘渔船到编组！")
                                del st.session_state.add_vessel_to_group
                                st.rerun()
                        with col2:
                            if st.button("? 取消", use_container_width=True):
                                del st.session_state.add_vessel_to_group
                                st.rerun()
                    else:
                        st.info("没有可添加的渔船")
                        if st.button("? 关闭"):
                            del st.session_state.add_vessel_to_group
                            st.rerun()
    with tab2:
        st.markdown("### ? 新建渔船编组")
        with st.form("new_group_form"):
            group_name = st.text_input("编组名称 *", placeholder="请输入编组名称")
            rule_description = st.text_area("规则说明", placeholder="请输入编组规则说明，如：按作业海域、船型等")
            st.write("**选择成员渔船:**")
            all_vessels = session.query(Vessel).all()
            if all_vessels:
                vessel_options = {v.id: v.name for v in all_vessels}
                selected_vessel_ids = st.multiselect("选择渔船", options=list(vessel_options.keys()), format_func=lambda x: vessel_options[x])
            else:
                st.warning("没有可用的渔船数据")
                selected_vessel_ids = []
            submit = st.form_submit_button("?? 创建编组", use_container_width=True, type="primary")
            if submit:
                if group_name:
                    new_group = VesselGroup(name=group_name, rule_description=rule_description)
                    session.add(new_group)
                    session.flush()
                    for vessel_id in selected_vessel_ids:
                        session.add(GroupVessel(group_id=new_group.id, vessel_id=vessel_id))
                    session.commit()
                    st.success("渔船编组创建成功！")
                    st.rerun()
                else: st.error("请输入编组名称！")


def show_statistics(user, session):
    show_header(user)
    st.markdown("## ?? 统计分析")
    
    col1, col2, col3 = st.columns(3)
    with col1: time_range = st.selectbox("时间范围", ["近7天", "近30天", "近3个月", "近半年", "全年"])
    with col2: start_date = st.date_input("开始日期", value=datetime.now().date() - timedelta(days=30))
    with col3: end_date = st.date_input("结束日期", value=datetime.now().date())
    
    if time_range == "近7天": start_date = datetime.now().date() - timedelta(days=7)
    elif time_range == "近30天": start_date = datetime.now().date() - timedelta(days=30)
    elif time_range == "近3个月": start_date = datetime.now().date() - timedelta(days=90)
    elif time_range == "近半年": start_date = datetime.now().date() - timedelta(days=180)
    elif time_range == "全年": start_date = datetime.now().date() - timedelta(days=365)
    
    st.markdown("---")
    col1, col2, col3, col4 = st.columns(4)
    total_vessels = session.query(Vessel).count()
    active_vessels = session.query(Vessel).filter_by(status=1).count()
    total_checks = session.query(SafetyCheck).filter(SafetyCheck.check_date >= start_date, SafetyCheck.check_date <= end_date).count()
    total_trainings = session.query(Training).filter(Training.start_time >= start_date, Training.start_time <= end_date).count()
    with col1: st.metric("?? 渔船总数", total_vessels)
    with col2: st.metric("? 活跃渔船", active_vessels)
    with col3: st.metric("?? 安全检查次数", total_checks)
    with col4: st.metric("?? 培训场次", total_trainings)
    
    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### ?? 安全检查趋势")
        check_trends = session.query(func.date(SafetyCheck.check_date).label('date'), func.count(SafetyCheck.id).label('count')).filter(SafetyCheck.check_date >= start_date, SafetyCheck.check_date <= end_date).group_by(func.date(SafetyCheck.check_date)).all()
        if check_trends:
            trend_df = pd.DataFrame(check_trends, columns=['date', 'count'])
            trend_df['date'] = pd.to_datetime(trend_df['date'])
            trend_df = trend_df.sort_values('date')
            fig_line = px.line(trend_df, x='date', y='count', title='每日安全检查次数')
            fig_line.update_layout(xaxis_title="日期", yaxis_title="检查次数", height=400)
            st.plotly_chart(fig_line, use_container_width=True)
        else: st.info("暂无安全检查数据")
    with col2:
        st.markdown("### ?? 隐患整改状态分布")
        rect_stats = session.query(Rectification.status, func.count(Rectification.id).label('count')).join(SafetyCheck).filter(SafetyCheck.check_date >= start_date, SafetyCheck.check_date <= end_date).group_by(Rectification.status).all()
        if rect_stats:
            status_labels = {0: '未整改', 1: '已整改', 2: '已审核'}
            pie_data = [(status_labels[s], c) for s, c in rect_stats]
            fig_pie = px.pie(values=[p[1] for p in pie_data], names=[p[0] for p in pie_data], title='隐患整改状态分布')
            fig_pie.update_layout(height=400)
            st.plotly_chart(fig_pie, use_container_width=True)
        else: st.info("暂无隐患整改数据")
    
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### ?? 证书到期统计")
        cert_expire_stats = session.query(func.sum(func.case((Certificate.expiry_date <= datetime.now().date(), 1), else_=0)).label('expired'), func.sum(func.case((Certificate.expiry_date > datetime.now().date(), 1), else_=0)).label('valid')).first()
        if cert_expire_stats and (cert_expire_stats[0] or cert_expire_stats[1]):
            expire_data = {'状态': ['已过期', '有效'], '数量': [cert_expire_stats[0] or 0, cert_expire_stats[1] or 0]}
            df_expire = pd.DataFrame(expire_data)
            fig_bar = px.bar(df_expire, x='状态', y='数量', title='证书有效期统计')
            fig_bar.update_layout(height=400)
            st.plotly_chart(fig_bar, use_container_width=True)
        else: st.info("暂无证书数据")
    with col2:
        st.markdown("### ?? 渔船类型分布")
        small_vessels = session.query(Vessel).filter(Vessel.tonnage < 50).count()
        medium_vessels = session.query(Vessel).filter(Vessel.tonnage >= 50, Vessel.tonnage < 200).count()
        large_vessels = session.query(Vessel).filter(Vessel.tonnage >= 200).count()
        if total_vessels > 0:
            size_data = {'类型': ['小型(<50吨)', '中型(50-200吨)', '大型(≥200吨)'], '数量': [small_vessels, medium_vessels, large_vessels]}
            df_size = pd.DataFrame(size_data)
            fig_bar2 = px.bar(df_size, x='类型', y='数量', title='渔船吨位分布')
            fig_bar2.update_layout(height=400)
            st.plotly_chart(fig_bar2, use_container_width=True)
        else: st.info("暂无渔船数据")


def show_system_settings(user, session):
    show_header(user)
    st.markdown("## ?? 系统设置")
    
    tab1, tab2, tab3, tab4 = st.tabs(["?? 用户管理", "?? 数据管理", "?? 系统信息", "?? 数据备份"])
    
    with tab1:
        st.markdown("### 用户管理")
        with st.expander("? 添加新用户"):
            with st.form("add_user_form"):
                col1, col2 = st.columns(2)
                with col1:
                    new_username = st.text_input("用户名 *")
                    new_name = st.text_input("姓名 *")
                    new_role = st.selectbox("角色", ["admin", "safety_officer", "fisherman"])
                with col2:
                    new_password = st.text_input("密码 *", type="password")
                    new_contact = st.text_input("联系方式")
                submit = st.form_submit_button("? 添加用户", use_container_width=True)
                if submit:
                    if new_username and new_name and new_password:
                        existing_user = session.query(User).filter_by(username=new_username).first()
                        if existing_user:
                            st.error("用户名已存在！")
                        else:
                            new_user = User(username=new_username, name=new_name, role=new_role, contact=new_contact)
                            new_user.set_password(new_password)
                            session.add(new_user)
                            session.commit()
                            st.success("用户添加成功！")
                            st.rerun()
                    else: st.error("请填写所有必填项！")
        st.markdown("---")
        users = session.query(User).order_by(User.created_at.desc()).all()
        if users:
            user_data = []
            for u in users:
                user_data.append({"ID": u.id, "用户名": u.username, "姓名": u.name, "角色": u.role, "联系方式": u.contact or "-", "创建时间": u.created_at.strftime("%Y-%m-%d %H:%M")})
            df_users = pd.DataFrame(user_data)
            st.dataframe(df_users, use_container_width=True, hide_index=True)
            st.markdown("---")
            st.markdown("### ??? 删除用户")
            col1, col2 = st.columns(2)
            with col1:
                delete_user_id = st.number_input("输入要删除的用户ID", min_value=1, step=1)
            with col2:
                if st.button("??? 删除用户", use_container_width=True, type="secondary"):
                    user_to_delete = session.query(User).filter_by(id=delete_user_id).first()
                    if user_to_delete:
                        if user_to_delete.username == 'admin':
                            st.error("不能删除默认管理员账户！")
                        else:
                            session.delete(user_to_delete)
                            session.commit()
                            st.success("用户已删除！")
                            st.rerun()
                    else: st.error("未找到该用户！")
        else: st.info("暂无用户数据")
    
    with tab2:
        st.markdown("### 数据管理")
        col1, col2, col3 = st.columns(3)
        with col1: st.metric("渔船总数", session.query(Vessel).count())
        with col2: st.metric("证书总数", session.query(Certificate).count())
        with col3: st.metric("检查记录", session.query(SafetyCheck).count())
        st.markdown("---")
        st.markdown("### ?? 数据清理")
        with st.expander("?? 危险操作 - 清理数据"):
            st.warning("以下操作不可逆，请谨慎操作！")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("??? 清空所有检查记录", use_container_width=True, type="secondary"):
                    session.query(SafetyCheck).delete()
                    session.query(Rectification).delete()
                    session.commit()
                    st.success("检查记录已清空！")
                    st.rerun()
            with col2:
                if st.button("??? 清空所有培训数据", use_container_width=True, type="secondary"):
                    session.query(TrainingRegistration).delete()
                    session.query(Training).delete()
                    session.commit()
                    st.success("培训数据已清空！")
                    st.rerun()
    
    with tab3:
        st.markdown("### 系统信息")
        st.info(f"""
        **系统名称:** 基层渔业服务中心管理系统
        **版本:** 1.0.0
        **部署模式:** {'?? 云部署' if IS_CLOUD else '?? 本地模式'}
        **开发框架:** Streamlit + SQLAlchemy
        **数据库:** SQLite
        **当前时间:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        """)
        st.markdown("### ?? 数据统计")
        stats_col1, stats_col2, stats_col3, stats_col4 = st.columns(4)
        with stats_col1: st.metric("渔船数量", session.query(Vessel).count())
        with stats_col2: st.metric("用户数量", session.query(User).count())
        with stats_col3: st.metric("证书数量", session.query(Certificate).count())
        with stats_col4: st.metric("培训数量", session.query(Training).count())
    
    with tab4:
        st.markdown("### 数据备份与恢复")
        st.info("系统使用 SQLite 数据库，数据文件位于程序同目录下的 `fisheries_management.db` 文件中。")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### ?? 备份数据")
            st.write("数据文件位置:")
            st.code("fisheries_management.db")
            st.write("您可以直接复制此文件进行备份。")
        with col2:
            st.markdown("#### ?? 恢复数据")
            uploaded_file = st.file_uploader("上传数据库文件", type=['db'])
            if uploaded_file is not None:
                with open("fisheries_management.db", "wb") as f:
                    f.write(uploaded_file.getbuffer())
                st.success("数据库文件已恢复！请重启应用生效。")


# ==================== 主程序 ====================

def main():
    st.set_page_config(
        page_title="基层渔业服务中心管理系统",
        page_icon="??",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    st.markdown("""
    <style>
        .main-header { font-size: 2rem; font-weight: bold; color: #1E88E5; margin-bottom: 1rem; }
        .sub-header { font-size: 1.5rem; font-weight: bold; color: #424242; margin-bottom: 0.5rem; }
        .metric-card { background-color: #F5F5F5; padding: 1rem; border-radius: 0.5rem; text-align: center; }
        .metric-value { font-size: 2rem; font-weight: bold; color: #1E88E5; }
        .metric-label { font-size: 0.9rem; color: #757575; }
    </style>
    """, unsafe_allow_html=True)
    
    db = DatabaseManager()
    current_user = db.get_current_user()
    
    if not current_user:
        show_login_page(db)
        return
    
    with db.get_session() as session:
        with st.sidebar:
            st.markdown(f'<div class="sub-header">?? {current_user.name}</div>', unsafe_allow_html=True)
            st.markdown(f"**角色:** {current_user.role}")
            st.markdown(f"**联系:** {current_user.contact or '未设置'}")
            st.markdown("---")
            menu_options = ["?? 首页", "?? 渔船档案", "?? 证书代办", "?? 安全检查", "?? 培训管理", "?? 渔船编组", "?? 统计分析"]
            if current_user.role == 'admin': menu_options.append("?? 系统设置")
            selected_menu = st.selectbox("导航菜单", menu_options)
            st.markdown("---")
            if st.button("?? 退出登录", use_container_width=True):
                db.logout()
                st.rerun()
        
        if selected_menu == "?? 首页": show_dashboard(current_user, session)
        elif selected_menu == "?? 渔船档案": show_vessel_manage(current_user, session)
        elif selected_menu == "?? 证书代办": show_certificate_manage(current_user, session)
        elif selected_menu == "?? 安全检查": show_safety_check(current_user, session)
        elif selected_menu == "?? 培训管理": show_training_manage(current_user, session)
        elif selected_menu == "?? 渔船编组": show_vessel_group(current_user, session)
        elif selected_menu == "?? 统计分析": show_statistics(current_user, session)
        elif selected_menu == "?? 系统设置":
            if current_user.role == 'admin': show_system_settings(current_user, session)
            else: st.warning("您没有访问此页面的权限！")


if __name__ == "__main__":
    main()