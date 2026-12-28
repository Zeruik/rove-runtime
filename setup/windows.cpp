// SPDX-License-Identifier: MIT
#include "windows.hpp"

#ifdef _MSC_VER
#pragma comment(linker, "\"/manifestdependency:type='win32' name='Microsoft.Windows.Common-Controls' version='6.0.0.0' processorArchitecture='*' publicKeyToken='6595b64144ccf1df' language='*'\"")
#endif

namespace {
using namespace setup;
constexpr int path_id=101, action_id=102, browse_id=103, check_id=104, apply_id=105,
              cancel_id=106, language_id=107, desktop_id=108, menu_id=109,
              startup_id=110, info_id=111, state_id=112, hint_id=113;
constexpr UINT completed=WM_APP+7;
constexpr wchar_t window_class[]=L"RoveRuntimeSetup";
constexpr COLORREF ink=RGB(16,21,27), dim=RGB(72,87,99), green=RGB(136,218,119),
                   aqua=RGB(56,184,193), pale=RGB(244,247,248), card=RGB(226,238,239),
                   white=RGB(255,255,255), muted=RGB(202,212,216);
constexpr int width=674,height=566;
inline void fill(HDC dc, const RECT& bounds, COLORREF color) {
    SetDCBrushColor(dc,color);
    FillRect(dc,&bounds,reinterpret_cast<HBRUSH>(GetStockObject(DC_BRUSH)));
}
inline void title(HWND control, const Str& text) { SetWindowTextW(control,text.c_str()); }
inline Str value(HWND control) {
    const int length=GetWindowTextLengthW(control);
    Str text(static_cast<std::size_t>(length)+1,L'\0');
    const int n=GetWindowTextW(control,text.data(),length+1);
    text.resize(static_cast<std::size_t>(std::max(n,0)));
    return text;
}
struct App {
    Context ctx;
    HWND win=nullptr;
    HFONT normal=nullptr,strong=nullptr,detail_font=nullptr,heading=nullptr;
    HICON logo=nullptr;
    int dpi=96;
    bool zh=PRIMARYLANGID(GetUserDefaultUILanguage())==LANG_CHINESE;
    bool review=false,busy=false,updating=false;
    std::thread task;
    Report result;
    Action active=Action::install;
    COLORREF severity=ink;

    explicit App(Context c) : ctx(std::move(c)) {}
    ~App() {
        if (task.joinable()) task.join();
        free_fonts();
    }
    void free_fonts() {
        for (auto f : {normal,strong,detail_font,heading}) if (f) DeleteObject(f);
        normal=strong=detail_font=heading=nullptr;
    }
    const wchar_t* tr(const wchar_t* en,const wchar_t* cn) const { return zh ? cn : en; }
    int px(int amount) const { return MulDiv(amount,dpi,96); }
    HWND item(int id) const { return GetDlgItem(win,id); }
    HFONT font(int size,int weight) const {
        return CreateFontW(-px(size),0,0,0,weight,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,
                           CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH|FF_SWISS,
                           tr(L"Segoe UI",L"Microsoft YaHei UI"));
    }
    void fonts() {
        free_fonts();
        normal=font(15,FW_NORMAL);
        strong=font(15,FW_SEMIBOLD);
        detail_font=font(13,FW_NORMAL);
        heading=font(27,FW_SEMIBOLD);
        for (int id=path_id;id<=hint_id;++id) {
            const auto face=(id==info_id || id==hint_id) ? detail_font :
                            (id==state_id || id==apply_id) ? strong : normal;
            SendMessageW(item(id),WM_SETFONT,reinterpret_cast<WPARAM>(face),TRUE);
        }
    }
    void add(int id,const wchar_t* kind,DWORD style,DWORD ex=0) const {
        auto h=CreateWindowExW(ex,kind,L"",WS_CHILD|WS_VISIBLE|style,0,0,1,1,win,
                  reinterpret_cast<HMENU>(static_cast<INT_PTR>(id)),GetModuleHandleW(nullptr),nullptr);
        require(h!=nullptr,"window_control");
    }
    void controls() {
        add(language_id,L"BUTTON",WS_TABSTOP|BS_OWNERDRAW);
        add(action_id,L"COMBOBOX",WS_TABSTOP|WS_VSCROLL|CBS_DROPDOWNLIST|CBS_HASSTRINGS|CBS_OWNERDRAWFIXED);
        add(check_id,L"BUTTON",WS_TABSTOP|BS_OWNERDRAW);
        add(path_id,L"EDIT",WS_TABSTOP|ES_AUTOHSCROLL|WS_BORDER);
        SendMessageW(item(path_id),EM_SETLIMITTEXT,1024,0);
        add(browse_id,L"BUTTON",WS_TABSTOP|BS_OWNERDRAW);
        for (int id : {desktop_id,menu_id,startup_id})
            add(id,L"BUTTON",WS_TABSTOP|BS_AUTOCHECKBOX);
        add(state_id,L"STATIC",SS_LEFT|SS_NOPREFIX);
        add(info_id,L"STATIC",SS_LEFT|SS_NOPREFIX);
        add(hint_id,L"STATIC",SS_LEFT|SS_NOPREFIX);
        add(cancel_id,L"BUTTON",WS_TABSTOP|BS_OWNERDRAW);
        add(apply_id,L"BUTTON",WS_TABSTOP|BS_OWNERDRAW);
        logo=static_cast<HICON>(LoadImageW(GetModuleHandleW(nullptr),MAKEINTRESOURCEW(1),
                                           IMAGE_ICON,64,64,LR_SHARED));
        title(item(path_id),default_root(ctx).native());
#ifdef ROVE_SETUP_TEST
        // Only the separate test binary has this property or a sandbox backend.
        zh=false;
#endif
        translate();
    }
    void arrange() const {
        const auto move=[this](int id,int x,int y,int w,int h) {
            MoveWindow(item(id),px(x),px(y),px(w),px(h),TRUE);
        };
        move(language_id,536,24,109,34);
        move(action_id,30,125,422,225);
        SendMessageW(item(action_id),CB_SETITEMHEIGHT,static_cast<WPARAM>(-1),px(26));
        SendMessageW(item(action_id),CB_SETITEMHEIGHT,0,px(25));
        move(check_id,464,125,180,32);
        move(path_id,30,201,505,33);
        SendMessageW(item(path_id),EM_SETMARGINS,EC_LEFTMARGIN|EC_RIGHTMARGIN,MAKELPARAM(px(8),px(8)));
        move(browse_id,546,201,98,33);
        move(hint_id,31,241,613,34);
        move(desktop_id,31,306,280,24);
        move(menu_id,335,306,309,24);
        move(startup_id,31,337,613,25);
        move(state_id,46,391,585,23);
        move(info_id,46,419,585,44);
        move(cancel_id,338,496,112,40);
        move(apply_id,463,496,181,40);
        InvalidateRect(win,nullptr,TRUE);
    }
    const wchar_t* verb(Action a) const {
        switch(a) {
        case Action::install: return tr(L"Install",L"安装");
        case Action::update: return tr(L"Update",L"更新");
        case Action::rollback: return tr(L"Roll back",L"回滚");
        case Action::verify: return tr(L"Verify",L"校验");
        case Action::uninstall: return tr(L"Uninstall",L"卸载");
        case Action::remove_links: return tr(L"Remove shortcuts",L"移除快捷方式");
        default: return tr(L"Check status",L"查看状态");
        }
    }
    Action chosen() const {
        const auto selection=SendMessageW(item(action_id),CB_GETCURSEL,0,0);
        return selection>=0 && selection<=5 ? static_cast<Action>(selection) : Action::install;
    }
    void status(const Str& line,const Str& detail,COLORREF tone=ink) {
        severity=tone;
        title(item(state_id),line);
        title(item(info_id),detail);
        InvalidateRect(item(state_id),nullptr,TRUE);
        InvalidateRect(item(info_id),nullptr,TRUE);
    }
    void refresh() {
        const auto action=chosen();
        const bool edit=!busy && !review;
        const bool links=(action==Action::install || action==Action::update);
        for (int id : {path_id,action_id,browse_id,check_id,language_id}) EnableWindow(item(id),edit);
#ifdef ROVE_SETUP_TEST
        EnableWindow(item(browse_id),FALSE);
#endif
        for (int id : {desktop_id,menu_id,startup_id}) {
            EnableWindow(item(id),edit && links);
            if (!links) SendMessageW(item(id),BM_SETCHECK,BST_UNCHECKED,0);
        }
        EnableWindow(item(cancel_id),!busy);
        EnableWindow(item(apply_id),!busy);
        title(item(cancel_id),review ? tr(L"Go back",L"返回修改") : tr(L"Close",L"关闭"));
        title(item(apply_id),busy ? tr(L"Working…",L"处理中…") :
              review ? tr(L"Confirm",L"确认执行") : verb(action));
        title(item(hint_id),action==Action::install ?
              tr(L"Choose a new or empty folder on a local drive. No administrator access is requested.",
                 L"请选择本地磁盘上的新目录或空目录。安装器不申请管理员权限。") :
              tr(L"Choose the existing installation folder. Changes apply to this location only.",
                 L"请选择已安装的根目录。操作仅针对该位置的安装。"));
        for (int id : {apply_id,cancel_id}) InvalidateRect(item(id),nullptr,TRUE);
    }
    void reset() {
        review=false;
        refresh();
        status(tr(L"Ready for local setup",L"已准备好本地安装"),
               tr(L"Shortcuts open the offline viewer. Existing Rove shortcuts follow version changes. "
                    "No file associations will change.",
                  L"快捷方式打开离线查看器。已有的受管快捷方式会随版本切换更新。文件关联保持原样。"));
    }
    void translate() {
        updating=true;
        const auto index=chosen();
        fonts();
        title(win,tr(L"Rove Runtime • Setup",L"Rove Runtime • 安装与维护"));
        title(item(language_id),tr(L"简体中文",L"English"));
        title(item(browse_id),tr(L"Browse…",L"浏览…"));
        title(item(check_id),verb(Action::status));
        title(item(desktop_id),tr(L"Desktop shortcut",L"桌面快捷方式"));
        title(item(menu_id),tr(L"Start menu shortcut",L"开始菜单快捷方式"));
        title(item(startup_id),tr(L"Open the offline viewer when I sign in to Windows",L"登录 Windows 时打开离线查看器"));
        const auto box=item(action_id);
        SendMessageW(box,CB_RESETCONTENT,0,0);
        for (int i=0;i<6;++i)
            SendMessageW(box,CB_ADDSTRING,0,reinterpret_cast<LPARAM>(verb(static_cast<Action>(i))));
        SendMessageW(box,CB_SETCURSEL,static_cast<WPARAM>(index),0);
        arrange();
        reset();
        updating=false;
    }
    void label(HDC dc,int x,int y,int w,int h,const Str& s,HFONT face,COLORREF color) const {
        RECT r{px(x),px(y),px(x+w),px(y+h)};
        const auto old=SelectObject(dc,face);
        SetTextColor(dc,color);
        SetBkMode(dc,TRANSPARENT);
        DrawTextW(dc,s.c_str(),-1,&r,DT_LEFT|DT_VCENTER|DT_SINGLELINE|DT_NOPREFIX);
        SelectObject(dc,old);
    }
    void paint(HDC dc) const {
        RECT client{};
        GetClientRect(win,&client);
        fill(dc,client,pale);
        fill(dc,{0,0,client.right,px(83)},ink);
        fill(dc,{0,px(81),client.right,px(83)},green);
        if (logo) DrawIconEx(dc,px(25),px(14),logo,px(53),px(53),0,nullptr,DI_NORMAL);
        label(dc,89,10,385,36,L"Rove Runtime",heading,white);
        label(dc,90,46,405,21,Str(tr(L"Setup & maintenance    ",L"安装与维护    "))+version,detail_font,green);
        label(dc,30,95,610,23,tr(L"Action",L"操作"),strong,ink);
        label(dc,30,171,610,22,tr(L"Installation folder",L"安装目录"),strong,ink);
        label(dc,30,275,610,22,tr(L"Optional shortcuts for this Windows account",L"可选快捷方式 · 仅当前账户"),strong,ink);
        fill(dc,{px(30),px(378),px(644),px(470)},card);
        fill(dc,{px(30),px(378),px(34),px(470)},aqua);
        label(dc,30,495,297,41,contact,detail_font,dim);
    }
    void draw_button(const DRAWITEMSTRUCT& b) const {
        if (b.CtlID==action_id) {
            const auto action=b.itemID<6 ? static_cast<Action>(b.itemID) : chosen();
            const bool selected=(b.itemState & ODS_SELECTED) && !(b.itemState & ODS_COMBOBOXEDIT);
            fill(b.hDC,b.rcItem,selected ? green : white);
            RECT line=b.rcItem;
            line.left+=px(7);
            const auto previous=SelectObject(b.hDC,normal);
            SetTextColor(b.hDC,(b.itemState & ODS_DISABLED) ? dim : ink);
            SetBkMode(b.hDC,TRANSPARENT);
            DrawTextW(b.hDC,verb(action),-1,&line,DT_LEFT|DT_VCENTER|DT_SINGLELINE|DT_NOPREFIX);
            SelectObject(b.hDC,previous);
            return;
        }
        const bool primary=b.CtlID==apply_id;
        const bool dark=b.CtlID==language_id;
        const bool disabled=(b.itemState & ODS_DISABLED)!=0;
        const bool pressed=(b.itemState & ODS_SELECTED)!=0;
        const auto background=disabled ? muted : pressed ? aqua :
                  primary ? (review && chosen()==Action::uninstall ? RGB(255,184,153) : green) :
                  dark ? RGB(43,58,68) : RGB(221,230,234);
        fill(b.hDC,b.rcItem,background);
        RECT rect=b.rcItem;
        const auto old=SelectObject(b.hDC,primary ? strong : normal);
        SetTextColor(b.hDC,disabled ? dim : dark && !pressed ? white : ink);
        SetBkMode(b.hDC,TRANSPARENT);
        DrawTextW(b.hDC,value(b.hwndItem).c_str(),-1,&rect,DT_CENTER|DT_VCENTER|DT_SINGLELINE|DT_NOPREFIX);
        SelectObject(b.hDC,old);
        if (b.itemState & ODS_FOCUS) { InflateRect(&rect,-3,-3); DrawFocusRect(b.hDC,&rect); }
    }
    void browse() {
#ifndef ROVE_SETUP_TEST
        Com<IFileOpenDialog> dialog;
        require(SUCCEEDED(CoCreateInstance(CLSID_FileOpenDialog,nullptr,CLSCTX_INPROC_SERVER,
                         IID_IFileOpenDialog,reinterpret_cast<void**>(&dialog.p))),"folder_dialog");
        FILEOPENDIALOGOPTIONS options{};
        require(SUCCEEDED(dialog.p->GetOptions(&options)) && SUCCEEDED(dialog.p->SetOptions(options|
                FOS_PICKFOLDERS|FOS_NOCHANGEDIR|FOS_FORCEFILESYSTEM|FOS_PATHMUSTEXIST|FOS_DONTADDTORECENT)),
                "folder_dialog");
        dialog.p->SetTitle(tr(L"Choose the Rove Runtime folder",L"选择 Rove Runtime 目录"));
        if (dialog.p->Show(win)!=S_OK) return;
        Com<IShellItem> picked;
        PWSTR text=nullptr;
        require(SUCCEEDED(dialog.p->GetResult(&picked.p)) &&
                SUCCEEDED(picked.p->GetDisplayName(SIGDN_FILESYSPATH,&text)), "folder_selection");
        std::unique_ptr<wchar_t,decltype(&CoTaskMemFree)> release(text,CoTaskMemFree);
        title(item(path_id),destination(ctx,text).wstring());
#endif
    }
    void begin(Action action) {
        const auto root=destination(ctx,value(item(path_id)));
        if (action!=Action::verify && action!=Action::status && !review) {
            review=true;
            refresh();
            const Str summary=Str(tr(L"Confirm this action • ",L"请确认操作 · "))+verb(action);
            const auto message= action==Action::uninstall ?
                    tr(L"Remove managed program files and unchanged shortcuts. Keep user recordings, "
                       L"projects and edited files. Go back to cancel.",
                       L"将移除受管程序和未改动的快捷方式，保留录制、项目和已修改文件。返回即可取消。") :
                action==Action::remove_links ?
                    tr(L"Remove only unchanged shortcuts created for this installation. Program files "
                       L"and user data remain.",
                       L"仅移除本次安装创建且未被修改的快捷方式。程序与个人数据都将保留。") :
                action==Action::rollback ?
                    tr(L"Activate the previous installed version and retarget its managed shortcuts. "
                       L"Go back to cancel.",
                       L"将重新启用上一个已安装的版本，并同步受管快捷方式。返回即可取消。") :
                    tr(L"Check the folder and optional settings above. Confirm to apply this package. "
                       L"Go back to cancel. Keep this window open until finished.",
                       L"请核对上方目录和可选设置。确认后将应用此安装包，返回即可取消。操作完成前请保留窗口。");
            status(summary,message);
#ifndef ROVE_SETUP_TEST
            SetFocus(item(cancel_id));
#endif
            return;
        }
        std::array<bool,3> links{};
        if (action==Action::install || action==Action::update)
            for (unsigned i=0;i<3;++i)
                links[i]=SendMessageW(item(desktop_id+static_cast<int>(i)),BM_GETCHECK,0,0)==BST_CHECKED;
        active=action;
        review=false;
        busy=true;
        refresh();
        status(tr(L"Working in the selected folder…",L"正在处理所选目录…"),
               tr(L"Please wait. Setup completes file changes before closing.",
                  L"请稍候。安装器将先完成文件操作再允许关闭。"));
        try {
            task=std::thread([this,action,root,links] {
                result=execute(ctx,action,root,links);
                PostMessageW(win,completed,0,0);
            });
        } catch (...) {
            busy=false;
            refresh();
            throw;
        }
    }
    void finish() {
        if (!busy || !task.joinable()) return;
        task.join();
        busy=false;
        refresh();
        const auto& r=result;
        if (!r.ok) {
            const auto error=r.error.empty() ? Str(L"manager_error") : r.error;
            if (error==L"journal_missing") {
                status(tr(L"Installation state missing",L"安装状态文件缺失"),
                       tr(L"Check folder access and retry Check status. If still missing, keep this folder and install in a new one.",
                          L"检查目录是否可读，再查看状态。若仍缺失，请保留原目录并安装到新目录。"),
                       RGB(160,49,29));
                return;
            }
            status(Str(tr(L"Unable to finish • ",L"操作未完成 · "))+error,
                   tr(L"Check the extracted package, folder access and checksums. Use Check status "
                       L"before trying again. No shortcut changes were made.",
                      L"请检查安装包是否完整、目录权限及校验和。重试前先查看状态。此次操作未改动快捷方式。"),
                   RGB(160,49,29));
            return;
        }
        for (int id : {desktop_id,menu_id,startup_id})
            SendMessageW(item(id),BM_SETCHECK,BST_UNCHECKED,0);
        Str message=Str(verb(active))+tr(L" • Complete",L" · 完成");
        Str detail=r.current.empty() ? tr(L"No active installation.",L"目录中没有启用的安装。") :
            Str(tr(L"Active ",L"当前版本 "))+r.current;
        if (!r.previous.empty()) detail+=Str(tr(L"   Previous ",L"   上一版本 "))+r.previous;
        if (r.changed) detail+=Str(tr(L"   Shortcuts changed ",L"   更改快捷方式 "))+std::to_wstring(r.changed);
        if (r.preserved) detail+=Str(tr(L"   Files kept ",L"   保留文件 "))+std::to_wstring(r.preserved);
        if (r.removing) {
            status(tr(L"Uninstall was interrupted",L"卸载曾中断"),
                   tr(L"Run Uninstall again to finish. Leave the program closed.",L"请保持应用关闭，再次执行卸载以完成操作。"),
                   RGB(133,73,0));
            return;
        }
        if (!r.pending.empty()) {
            status(tr(L"Interrupted version change",L"版本切换曾中断"),
                   detail+tr(L"   Pending ",L"   待完成版本 ")+r.pending,RGB(133,73,0));
            return;
        }
        if (r.warnings) {
            message=tr(L"Check shortcuts • Some changes were skipped",L"请检查快捷方式 · 部分操作未执行");
            detail+=tr(L"\nA shortcut was edited, unavailable or could not be verified.",
                       L"\n快捷方式被改动、不可用或未通过校验。");
        }
        status(message,detail,r.warnings ? RGB(133,73,0) : RGB(17,103,69));
    }
    void command(int id,int event) {
        if (busy || updating) return;
        if (id==cancel_id || id==IDCANCEL) {
            if (review) {
                reset();
                status(tr(L"Cancelled",L"已取消"),
                       tr(L"No changes applied. You can edit the options above.",L"未应用更改。可继续调整上方选项。"));
            } else DestroyWindow(win);
            return;
        }
        if (id==apply_id || id==IDOK) {
            if (review && id==IDOK) return;
            begin(chosen());
            return;
        }
        if (review) return;
        if (id==check_id) begin(Action::status);
        else if (id==language_id) { zh=!zh; translate(); }
        else if (id==browse_id) browse();
        else if ((id==action_id && event==CBN_SELCHANGE) || (id==path_id && event==EN_CHANGE)) reset();
    }
    void resize(int resolution, const RECT* proposed=nullptr) {
        dpi=resolution;
        RECT size{0,0,px(width),px(height)};
        AdjustWindowRectExForDpi(&size,static_cast<DWORD>(GetWindowLongPtrW(win,GWL_STYLE)),
                                 FALSE,0,static_cast<UINT>(dpi));
        const int w=size.right-size.left,h=size.bottom-size.top;
        RECT work{};
        SystemParametersInfoW(SPI_GETWORKAREA,0,&work,0);
        const int x=proposed ? proposed->left : work.left+std::max(0L,(work.right-work.left-w)/2);
        const int y=proposed ? proposed->top : work.top+std::max(0L,(work.bottom-work.top-h)/2);
        SetWindowPos(win,nullptr,x,y,w,h,SWP_NOZORDER|SWP_NOACTIVATE);
        fonts();
        arrange();
    }
#ifdef ROVE_SETUP_TEST
    LRESULT capture() {
        // The test may capture a blank destination only. Never save a personal path.
        if (!value(item(path_id)).empty() || busy || review) return 0;
        RECT rect{};
        GetClientRect(win,&rect);
        const auto w=rect.right,h=rect.bottom;
        if (w<320 || h<240 || w>4096 || h>4096) return 0;
        BITMAPINFO info{};
        info.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
        info.bmiHeader.biWidth=w;
        info.bmiHeader.biHeight=-h;
        info.bmiHeader.biPlanes=1;
        info.bmiHeader.biBitCount=32;
        info.bmiHeader.biCompression=BI_RGB;
        auto size=static_cast<std::size_t>(w)*static_cast<std::size_t>(h)*4;
        Bytes capture(8+size);
        HDC dc=CreateCompatibleDC(nullptr);
        void* bits=nullptr;
        HBITMAP image=CreateDIBSection(dc,&info,DIB_RGB_COLORS,&bits,nullptr,0);
        if (!dc || !image || !bits) {
            if (image) DeleteObject(image);
            if (dc) DeleteDC(dc);
            return 0;
        }
        const auto old=SelectObject(dc,image);
        SendMessageW(win,WM_PRINT,reinterpret_cast<WPARAM>(dc),PRF_CLIENT|PRF_CHILDREN);
        GdiFlush();
        std::memcpy(capture.data(),&w,4);
        std::memcpy(capture.data()+4,&h,4);
        std::memcpy(capture.data()+8,bits,size);
        SelectObject(dc,old);
        DeleteObject(image);
        DeleteDC(dc);
        LockedFile out(ctx.sandbox/(zh ? L"setup-zh.raw" : L"setup-en.raw"),true);
        out.write(capture);
        out.commit();
        return 1;
    }
#endif
    static LRESULT CALLBACK proc(HWND h,UINT msg,WPARAM wp,LPARAM lp) {
        if (msg==WM_NCCREATE) {
            auto* data=reinterpret_cast<CREATESTRUCTW*>(lp);
            auto* self=static_cast<App*>(data->lpCreateParams);
            self->win=h;
            SetWindowLongPtrW(h,GWLP_USERDATA,reinterpret_cast<LONG_PTR>(self));
        }
        auto* app=reinterpret_cast<App*>(GetWindowLongPtrW(h,GWLP_USERDATA));
        if (!app) return DefWindowProcW(h,msg,wp,lp);
        try {
            switch (msg) {
            case WM_CREATE: app->controls(); return 0;
            case WM_DPICHANGED: app->resize(HIWORD(wp),reinterpret_cast<const RECT*>(lp)); return 0;
            case WM_ERASEBKGND: return 1;
            case WM_PAINT: {
                PAINTSTRUCT ps{};
                const auto dc=BeginPaint(h,&ps);
                app->paint(dc);
                EndPaint(h,&ps);
                return 0;
            }
            case WM_PRINTCLIENT: app->paint(reinterpret_cast<HDC>(wp)); return 0;
#ifdef ROVE_SETUP_TEST
            // DefWindowProc skips hidden controls when PRF_CHECKVISIBLE is set.
            // Compose their actual native WM_PRINT surfaces without ever showing the window.
            case WM_APP+8: return app->capture();
            case WM_PRINT: {
                const auto dc=reinterpret_cast<HDC>(wp);
                app->paint(dc);
                for (HWND child=GetWindow(h,GW_CHILD);child;child=GetWindow(child,GW_HWNDNEXT)) {
                    RECT bounds{};
                    GetWindowRect(child,&bounds);
                    MapWindowPoints(nullptr,h,reinterpret_cast<POINT*>(&bounds),2);
                    const int saved=SaveDC(dc);
                    IntersectClipRect(dc,bounds.left,bounds.top,bounds.right,bounds.bottom);
                    SetViewportOrgEx(dc,bounds.left,bounds.top,nullptr);
                    SendMessageW(child,WM_PRINT,wp,PRF_NONCLIENT|PRF_CLIENT|PRF_ERASEBKGND|PRF_CHILDREN);
                    RestoreDC(dc,saved);
                }
                return 0;
            }
#endif
            case WM_MEASUREITEM:
                if (wp==action_id) {
                    reinterpret_cast<MEASUREITEMSTRUCT*>(lp)->itemHeight=app->px(25);
                    return TRUE;
                }
                break;
            case WM_DRAWITEM: app->draw_button(*reinterpret_cast<DRAWITEMSTRUCT*>(lp)); return TRUE;
            case WM_CTLCOLORBTN:
            case WM_CTLCOLORSTATIC: {
                const auto dc=reinterpret_cast<HDC>(wp);
                const auto id=GetDlgCtrlID(reinterpret_cast<HWND>(lp));
                const auto bg=(id==info_id || id==state_id) ? card : pale;
                SetTextColor(dc,id==state_id ? app->severity : id==hint_id || id==info_id ? dim : ink);
                SetBkColor(dc,bg);
                SetDCBrushColor(dc,bg);
                return reinterpret_cast<LRESULT>(GetStockObject(DC_BRUSH));
            }
            case WM_COMMAND:
                app->command(LOWORD(wp),HIWORD(wp));
                return 0;
            case completed: app->finish(); return 0;
            case WM_CLOSE:
                if (!app->busy) DestroyWindow(h);
                return 0;
            case WM_DESTROY:
                PostQuitMessage(0);
                return 0;
            }
        } catch (const std::exception&) {
            if (msg==WM_CREATE) return -1;
            app->status(app->tr(L"Choose a valid local folder",L"请选择有效的本地目录"),
                        app->tr(L"Use an absolute path on a local drive. Avoid links, network paths "
                                 L"and device names.",
                                L"请使用本地磁盘的绝对路径，不要使用链接、网络路径或设备名称。"),
                        RGB(160,49,29));
            return 0;
        }
        return DefWindowProcW(h,msg,wp,lp);
    }
};
} // namespace

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE,PWSTR,int show) {
    try {
        SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
        Apartment apt;
        require(SUCCEEDED(apt.result),"com");
        INITCOMMONCONTROLSEX controls{sizeof(INITCOMMONCONTROLSEX),ICC_STANDARD_CLASSES};
        require(InitCommonControlsEx(&controls)!=FALSE,"common_controls");
        App app(context());
        WNDCLASSEXW wc{};
        wc.cbSize=sizeof(wc);
        wc.lpfnWndProc=App::proc;
        wc.hInstance=instance;
        wc.hIcon=LoadIconW(instance,MAKEINTRESOURCEW(1));
        wc.hCursor=LoadCursorW(nullptr,MAKEINTRESOURCEW(32512));
        wc.lpszClassName=window_class;
        require(RegisterClassExW(&wc)!=0,"window_class");
        HWND h=CreateWindowExW(0,window_class,L"Rove Runtime",WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|
                    WS_MINIMIZEBOX|WS_CLIPCHILDREN,CW_USEDEFAULT,CW_USEDEFAULT,width,height,
                    nullptr,nullptr,instance,&app);
        require(h!=nullptr,"window");
        app.resize(static_cast<int>(GetDpiForWindow(h)));
#ifndef ROVE_SETUP_TEST
        ShowWindow(h,show);
        UpdateWindow(h);
#else
        (void)show;
        // Keep composition active for the native combo box. The window is fully
        // transparent, outside the virtual monitor area, never activated or listed.
        SetWindowLongPtrW(h,GWL_EXSTYLE,WS_EX_TOOLWINDOW|WS_EX_NOACTIVATE|WS_EX_LAYERED);
        require(SetLayeredWindowAttributes(h,0,0,LWA_ALPHA)!=FALSE,"test_transparency");
        require(SetWindowPos(h,nullptr,GetSystemMetrics(SM_XVIRTUALSCREEN)-5000,
                             GetSystemMetrics(SM_YVIRTUALSCREEN)-5000,0,0,
                             SWP_NOSIZE|SWP_NOACTIVATE|SWP_NOZORDER|SWP_SHOWWINDOW)!=FALSE,"test_placement");
        SetPropW(h,L"RoveSetupSandbox/v1",reinterpret_cast<HANDLE>(INT_PTR{1}));
#endif
        MSG msg{};
        while (GetMessageW(&msg,nullptr,0,0)>0) {
            if (!IsDialogMessageW(h,&msg)) {
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
            }
        }
        return static_cast<int>(msg.wParam);
    } catch (const std::exception&) {
#ifndef ROVE_SETUP_TEST
        MessageBoxW(nullptr,L"Open the complete package from a local folder.\n"
                          L"请从本地目录打开完整解压的安装包。",L"Rove Runtime",MB_OK|MB_ICONERROR);
#endif
        return 2;
    }
}
