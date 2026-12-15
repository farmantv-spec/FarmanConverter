import sys, os, shutil, subprocess, threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageTk

def get_ffmpeg_path():
    if getattr(sys, "frozen", False):
        bundled = os.path.join(sys._MEIPASS, "ffmpeg")
        if os.path.exists(bundled):
            return bundled
    return shutil.which("ffmpeg") or "/usr/local/bin/ffmpeg"

FFMPEG_BIN = get_ffmpeg_path()
os.environ["PATH"] = "/usr/local/bin:/opt/homebrew/bin:" + os.environ.get("PATH", "")

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

if DND_AVAILABLE:
    class BaseWindow(ctk.CTk, TkinterDnD.DnDWrapper):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.TkdndVersion = TkinterDnD._require(self)
else:
    class BaseWindow(ctk.CTk):
        pass


class BeforeAfterPreviewWindow(ctk.CTkToplevel):
    """پەنجەرەی پێشبینینی پێش و دوای چاککردن بە سلایدەری بەراوردکاری و دوگمەی پاشەکەوتکردن"""

    def __init__(self, parent, before_img: Image.Image, after_img: Image.Image, title_text: str, output_dir: str):
        super().__init__(parent)
        self.title(f"پێشبینینی پێش و دوای — {title_text}")
        self.geometry("980x720")
        self.minsize(760, 560)
        self.grab_set()

        self.full_after_img = after_img
        self.base_name = os.path.splitext(title_text)[0]
        self.output_dir = output_dir

        max_w, max_h = 880, 500
        ratio = min(max_w / before_img.width, max_h / before_img.height, 1.0)
        self.disp_w = int(before_img.width * ratio)
        self.disp_h = int(before_img.height * ratio)

        self.before_disp = before_img.resize((self.disp_w, self.disp_h), Image.Resampling.LANCZOS)
        self.after_disp = after_img.resize((self.disp_w, self.disp_h), Image.Resampling.LANCZOS)

        self.split_ratio = 0.5
        self.setup_preview_ui()
        self.render_comparison()

    def setup_preview_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(15, 5))

        ctk.CTkLabel(
            header,
            text="⬅️ پێش نوێکردنەوە (Original Vintage)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#94A3B8",
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text="دوای نوێکردنەوە (Pro Restored) ➡️",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#10B981",
        ).pack(side="right")

        self.canvas = tk.Canvas(
            self,
            width=self.disp_w,
            height=self.disp_h,
            bg="#0F172A",
            highlightthickness=2,
            highlightbackground="#F59E0B",
            cursor="sb_h_double_arrow",
        )
        self.canvas.pack(pady=10)
        self.canvas.bind("<B1-Motion>", self.on_drag_canvas)
        self.canvas.bind("<Button-1>", self.on_drag_canvas)

        control_frame = ctk.CTkFrame(self, fg_color="transparent")
        control_frame.pack(fill="x", padx=40, pady=(5, 10))

        self.slider = ctk.CTkSlider(
            control_frame,
            from_=0.0,
            to=1.0,
            number_of_steps=250,
            progress_color="#F59E0B",
            button_color="#F59E0B",
            command=self.on_slider_change,
        )
        self.slider.set(0.5)
        self.slider.pack(fill="x", pady=5)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=40, pady=(5, 15))

        ctk.CTkLabel(
            btn_row,
            text="سلایدەرەکە بجوڵێنە بۆ بینینی جیاوازییەکە",
            font=ctk.CTkFont(size=12),
            text_color="#94A3B8",
        ).pack(side="left")

        ctk.CTkButton(
            btn_row,
            text="💾 پاشەکەوتکردنی وێنە چاککراوەکە (Save Restored)",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#10B981",
            hover_color="#059669",
            height=38,
            command=self.save_restored_now,
        ).pack(side="right")

    def save_restored_now(self):
        save_path = filedialog.asksaveasfilename(
            initialdir=self.output_dir,
            initialfile=f"{self.base_name}_restored.png",
            defaultextension=".png",
            filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg")],
        )
        if save_path:
            self.full_after_img.save(save_path, quality=98)
            messagebox.showinfo("سەرکەوتوو بوو", f"وێنە چاککراوەکە بە سەرکەوتوویی پاشەکەوت کرا:\n{save_path}")

    def on_slider_change(self, value):
        self.split_ratio = float(value)
        self.render_comparison()

    def on_drag_canvas(self, event):
        ratio = max(0.0, min(1.0, event.x / self.disp_w))
        self.split_ratio = ratio
        self.slider.set(ratio)
        self.render_comparison()

    def render_comparison(self):
        split_x = int(self.disp_w * self.split_ratio)
        combined = self.after_disp.copy()
        if split_x > 0:
            left_crop = self.before_disp.crop((0, 0, split_x, self.disp_h))
            combined.paste(left_crop, (0, 0))

        self.tk_img = ImageTk.PhotoImage(combined)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)

        self.canvas.create_line(split_x, 0, split_x, self.disp_h, fill="#F59E0B", width=3)
        mid_y = self.disp_h // 2
        self.canvas.create_oval(
            split_x - 15, mid_y - 15, split_x + 15, mid_y + 15,
            fill="#F59E0B", outline="#0F172A", width=2
        )
        self.canvas.create_text(split_x, mid_y, text="↔", fill="#0F172A", font=("Arial", 13, "bold"))


class UniversalProConverter(BaseWindow):
    def __init__(self):
        super().__init__()

        self.title("Farman Studio Pro — Universal Media Converter & AI v3.0")
        self.geometry("1060x740")
        self.minsize(950, 680)

        self.selected_files = []
        self.output_dir = os.path.expanduser("~/Desktop/Converted_Files")
        os.makedirs(self.output_dir, exist_ok=True)

        self.categories = {
            "✨ نوێکردنەوەی زیرەکی وێنەی کۆن (AI Restore)": [
                "چاککردنی تەواو + تیژکردن + 2x HD (Pro Restore)",
                "لابردنی خەت و درز + ڕێکخستنی ڕووناکی (Clean & Sharp)",
                "زیندووکردنەوەی ڕەنگ و کۆنتراست (Vivid Color Boost)",
            ],
            "🔍 ئەپسکێڵی وێنە (Photo Upscale)": ["2x (Double HD)", "4x (Ultra 4K)"],
            "🚀 ئەپسکێڵی ڤیدیۆ (Video Upscale)": ["1080p Full HD", "2160p 4K UHD"],
            "🎬 ڤیدیۆ (Video)": ["mp4", "mov", "mkv", "avi", "webm", "gif"],
            "🎵 دەنگ (Audio)": ["mp3", "wav", "aac", "flac", "ogg", "m4a"],
            "🖼️ وێنە (Image)": ["png", "jpg", "webp", "bmp", "tiff", "ico", "pdf"],
        }

        self.setup_ui()
        self.setup_drag_and_drop()

    def setup_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=285, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(9, weight=1)

        self.logo_label = ctk.CTkLabel(
            self.sidebar,
            text="⚡ FARMAN STUDIO\nPRO CONVERTER & AI v3.0",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#F59E0B",
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 12))

        ctk.CTkLabel(
            self.sidebar,
            text="ئامراز یان جۆری فایل:",
            anchor="w",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=1, column=0, padx=20, pady=(5, 0), sticky="ew")

        self.category_var = ctk.StringVar(value="✨ نوێکردنەوەی زیرەکی وێنەی کۆن (AI Restore)")
        self.category_menu = ctk.CTkOptionMenu(
            self.sidebar,
            values=list(self.categories.keys()),
            variable=self.category_var,
            command=self.update_format_options,
            height=36,
        )
        self.category_menu.grid(row=2, column=0, padx=20, pady=(5, 12), sticky="ew")

        self.target_label = ctk.CTkLabel(
            self.sidebar, text="شێوازی چاککردن (Restoration Mode):", anchor="w"
        )
        self.target_label.grid(row=3, column=0, padx=20, pady=(5, 0), sticky="ew")

        self.target_format_var = ctk.StringVar(value="چاککردنی تەواو + تیژکردن + 2x HD (Pro Restore)")
        self.format_menu = ctk.CTkOptionMenu(
            self.sidebar,
            values=self.categories["✨ نوێکردنەوەی زیرەکی وێنەی کۆن (AI Restore)"],
            variable=self.target_format_var,
            height=36,
        )
        self.format_menu.grid(row=4, column=0, padx=20, pady=(5, 12), sticky="ew")

        adv_frame = ctk.CTkFrame(self.sidebar, fg_color="#1E293B", corner_radius=8)
        adv_frame.grid(row=5, column=0, padx=15, pady=6, sticky="ew")

        ctk.CTkLabel(
            adv_frame,
            text="🎛️ ڕێکخستنی وردی چاککردن",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#FBBF24",
        ).pack(pady=(8, 2))

        ctk.CTkLabel(adv_frame, text="ئاستی تیژکردنەوەی ڕووخسار (Sharpness):", font=ctk.CTkFont(size=11)).pack(anchor="w", padx=12)
        self.sharp_slider = ctk.CTkSlider(adv_frame, from_=1.0, to=3.5, number_of_steps=25)
        self.sharp_slider.set(2.4)
        self.sharp_slider.pack(fill="x", padx=12, pady=(2, 8))

        ctk.CTkLabel(adv_frame, text="لابردنی خەت و ژاوەژاو (Denoise):", font=ctk.CTkFont(size=11)).pack(anchor="w", padx=12)
        self.denoise_slider = ctk.CTkSlider(adv_frame, from_=1, to=5, number_of_steps=4)
        self.denoise_slider.set(3)
        self.denoise_slider.pack(fill="x", padx=12, pady=(2, 10))

        ctk.CTkLabel(self.sidebar, text="کوالێتی پاشەکەوتکردن:", anchor="w").grid(
            row=6, column=0, padx=20, pady=(5, 0), sticky="ew"
        )
        self.quality_var = ctk.StringVar(value="بەرز (High - Original)")
        self.quality_menu = ctk.CTkOptionMenu(
            self.sidebar,
            values=["بەرز (High - Original)", "مامناوەند (Medium - Balanced)", "نزم (Low - Small Size)"],
            variable=self.quality_var,
            height=34,
        )
        self.quality_menu.grid(row=7, column=0, padx=20, pady=(4, 12), sticky="ew")

        quick_frame = ctk.CTkFrame(self.sidebar, fg_color="#1E293B", corner_radius=8)
        quick_frame.grid(row=8, column=0, padx=15, pady=4, sticky="ew")

        ctk.CTkButton(
            quick_frame,
            text="✨ نوێکردنەوەی وێنەی کۆن",
            fg_color="#059669",
            hover_color="#047857",
            height=32,
            command=lambda: self.select_quick_tool("✨ نوێکردنەوەی زیرەکی وێنەی کۆن (AI Restore)"),
        ).pack(fill="x", padx=10, pady=(8, 4))

        ctk.CTkButton(
            quick_frame,
            text="🔍 ئەپسکێڵی وێنە (4K)",
            fg_color="#0284C7",
            hover_color="#0369A1",
            height=32,
            command=lambda: self.select_quick_tool("🔍 ئەپسکێڵی وێنە (Photo Upscale)"),
        ).pack(fill="x", padx=10, pady=4)

        ctk.CTkButton(
            quick_frame,
            text="🚀 ئەپسکێڵی ڤیدیۆ (4K/HD)",
            fg_color="#7C3AED",
            hover_color="#6D28D9",
            height=32,
            command=lambda: self.select_quick_tool("🚀 ئەپسکێڵی ڤیدیۆ (Video Upscale)"),
        ).pack(fill="x", padx=10, pady=(4, 8))

        self.folder_btn = ctk.CTkButton(
            self.sidebar,
            text="📁 شوێنی پاشەکەوتکردن",
            fg_color="#334155",
            hover_color="#475569",
            command=self.choose_output_dir,
        )
        self.folder_btn.grid(row=9, column=0, padx=20, pady=(10, 4), sticky="sew")

        self.folder_label = ctk.CTkLabel(
            self.sidebar,
            text="Folder: .../Converted_Files",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8",
        )
        self.folder_label.grid(row=10, column=0, padx=20, pady=(0, 12), sticky="s")

        self.main_frame = ctk.CTkFrame(self, corner_radius=12, fg_color="#0F172A")
        self.main_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_rowconfigure(1, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)

        self.top_bar = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.top_bar.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        self.add_btn = ctk.CTkButton(
            self.top_bar,
            text="+ زیادکردنی فایلەکان",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=40,
            command=self.add_files,
        )
        self.add_btn.pack(side="left", padx=(0, 8))

        self.preview_btn = ctk.CTkButton(
            self.top_bar,
            text="👁️ پێشبینینی پێش و دوای",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#0D9488",
            hover_color="#0F766E",
            height=40,
            command=self.open_before_after_preview,
        )
        self.preview_btn.pack(side="left", padx=(0, 8))

        self.clear_btn = ctk.CTkButton(
            self.top_bar,
            text="🗑️ سڕینەوە",
            fg_color="#DC2626",
            hover_color="#B91C1C",
            height=40,
            width=100,
            command=self.clear_files,
        )
        self.clear_btn.pack(side="left")

        self.mode_badge = ctk.CTkLabel(
            self.top_bar,
            text="دۆخ: ✨ نوێکردنەوەی وێنەی کۆن",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#FBBF24",
        )
        self.mode_badge.pack(side="right", padx=5)

        self.file_textbox = ctk.CTkTextbox(
            self.main_frame,
            font=ctk.CTkFont(family="Menlo", size=13),
            fg_color="#1E293B",
            border_width=2,
            border_color="#334155",
        )
        self.file_textbox.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        self.show_empty_hint()

        self.bottom_bar = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.bottom_bar.grid(row=2, column=0, padx=20, pady=(10, 20), sticky="ew")
        self.bottom_bar.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            self.bottom_bar,
            text="ئامادەیە بۆ جێبەجێکردن",
            anchor="w",
            text_color="#94A3B8",
        )
        self.status_label.grid(row=0, column=0, sticky="ew", pady=(0, 5))

        self.progress_bar = ctk.CTkProgressBar(self.bottom_bar, height=12)
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=(0, 15))
        self.progress_bar.set(0)

        self.convert_btn = ctk.CTkButton(
            self.bottom_bar,
            text="⚡ دەستپێکردن (Start)",
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#D97706",
            hover_color="#B45309",
            height=45,
            width=210,
            command=self.start_conversion_thread,
        )
        self.convert_btn.grid(row=0, column=1, rowspan=2)

    def setup_drag_and_drop(self):
        if not DND_AVAILABLE:
            return
        for widget in (self.file_textbox, self.main_frame):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<DropEnter>>", lambda e: self.file_textbox.configure(border_color="#F59E0B"))
            widget.dnd_bind("<<DropLeave>>", lambda e: self.file_textbox.configure(border_color="#334155"))
            widget.dnd_bind("<<Drop>>", self.on_drop_files)

    def on_drop_files(self, event):
        self.file_textbox.configure(border_color="#334155")
        dropped_paths = self.tk.splitlist(event.data)
        added = 0
        for path in dropped_paths:
            if os.path.isfile(path) and path not in self.selected_files:
                self.selected_files.append(path)
                added += 1
            elif os.path.isdir(path):
                for root, _, files in os.walk(path):
                    for f in files:
                        if not f.startswith("."):
                            full_p = os.path.join(root, f)
                            if full_p not in self.selected_files:
                                self.selected_files.append(full_p)
                                added += 1
        self.refresh_file_list()
        self.status_label.configure(text=f"✅ {added} فایلی نوێ زیاد کران.")

    def show_empty_hint(self):
        self.file_textbox.configure(state="normal")
        self.file_textbox.delete("0.0", "end")
        self.file_textbox.insert(
            "0.0",
            "هیچ فایلێک زیاد نەکراوە...\n"
            "📥 وێنە کۆنەکانت ڕابکێشە ئێرە (Drag & Drop) یان کلیک لە '+ زیادکردنی فایلەکان' بکە.\n"
            "👁️ پاشان کلیک لە 'پێشبینینی پێش و دوای' بکە بۆ بینینی ئەنجامی چاککردنەکە.\n",
        )
        self.file_textbox.configure(state="disabled")

    def select_quick_tool(self, tool_name):
        self.category_var.set(tool_name)
        self.update_format_options(tool_name)

    def update_format_options(self, choice):
        options = self.categories[choice]
        self.format_menu.configure(values=options)
        self.target_format_var.set(options[0])
        self.mode_badge.configure(text=f"دۆخ: {choice.split('(')[0].strip()}")

    def choose_output_dir(self):
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir = folder
            short_path = f".../{os.path.basename(folder)}" if len(folder) > 25 else folder
            self.folder_label.configure(text=f"Folder: {short_path}")

    def add_files(self):
        files = filedialog.askopenfilenames(title="فایلەکان هەڵبژێرە")
        if files:
            for f in files:
                if f not in self.selected_files:
                    self.selected_files.append(f)
            self.refresh_file_list()

    def clear_files(self):
        self.selected_files.clear()
        self.progress_bar.set(0)
        self.status_label.configure(text="لیستەکە پاککرایەوە")
        self.show_empty_hint()

    def refresh_file_list(self):
        if not self.selected_files:
            self.show_empty_hint()
            return
        self.file_textbox.configure(state="normal")
        self.file_textbox.delete("0.0", "end")
        for idx, path in enumerate(self.selected_files, start=1):
            size_mb = os.path.getsize(path) / (1024 * 1024)
            self.file_textbox.insert("end", f"[{idx}] {os.path.basename(path)}  ({size_mb:.2f} MB)\n")
        self.file_textbox.configure(state="disabled")

    def log_message(self, msg):
        self.file_textbox.configure(state="normal")
        self.file_textbox.insert("end", f"\n{msg}")
        self.file_textbox.see("end")
        self.file_textbox.configure(state="disabled")

    # --- بزوێنەری بەهێزی چاککردنەوەی وێنەی کۆن (v3.0 High-Impact Engine) ---
    def advanced_restore_engine(self, pil_img: Image.Image, mode_opt: str) -> Image.Image:
        denoise_level = int(self.denoise_slider.get())
        sharp_level = float(self.sharp_slider.get())

        # ١. پاککردنەوەی نەرم بۆ لابردنی دەنکۆڵە و خاڵی وێنە کۆنەکە بەبێ تێکدانی ڕووخسار
        cleaned = pil_img.copy()
        if denoise_level >= 2:
            cleaned = cleaned.filter(ImageFilter.MedianFilter(size=3))
        if denoise_level >= 4:
            cleaned = cleaned.filter(ImageFilter.GaussianBlur(radius=0.6))

        # ٢. ڕێکخستنی هاوسەنگی ڕووناکی و ڕەنگ بە شێوەی سروشتی (بەبێ سووتاندنی سپیاییەکان)
        arr = np.asarray(cleaned, dtype=np.float32) / 255.0
        # کەمێک تۆخکردنەوەی تاریکییە کاڵبووەکان و پاراستنی ڕووناکییەکان
        arr = np.clip(np.power(arr, 1.08), 0.0, 1.0)
        restored = Image.fromarray((arr * 255).astype(np.uint8))

        # ٣. تیژکردنەوەی نەرم و وردی چاو و لێوارەکان
        percent_val = int(55 * sharp_level)
        restored = restored.filter(ImageFilter.UnsharpMask(radius=1.4, percent=percent_val, threshold=4))

        # ٤. گەورەکردن و جوانکردنی کۆتایی
        if "Pro Restore" in mode_opt:
            restored = ImageEnhance.Color(restored).enhance(1.15)
            restored = ImageEnhance.Contrast(restored).enhance(1.06)
            restored = restored.resize(
                (restored.width * 2, restored.height * 2), Image.Resampling.LANCZOS
            )
            restored = restored.filter(ImageFilter.SMOOTH)
            restored = restored.filter(ImageFilter.UnsharpMask(radius=1.2, percent=45, threshold=4))
        elif "Vivid Color" in mode_opt:
            restored = ImageEnhance.Color(restored).enhance(1.28)
            restored = ImageEnhance.Contrast(restored).enhance(1.10)

        return restored

    def process_image_object(self, input_path: str, category: str, target_opt: str) -> Image.Image:
        img = Image.open(input_path).convert("RGB")

        if "ئەپسکێڵی وێنە" in category:
            scale = 4 if "4x" in target_opt else 2
            new_size = (img.width * scale, img.height * scale)
            out_img = img.resize(new_size, Image.Resampling.LANCZOS)
            out_img = out_img.filter(ImageFilter.UnsharpMask(radius=1.8, percent=160, threshold=2))
            return out_img

        elif "نوێکردنەوەی" in category:
            return self.advanced_restore_engine(img, target_opt)

        return img

    def open_before_after_preview(self):
        if not self.selected_files:
            messagebox.showwarning("ئاگاداری", "تکایە سەرەتا وێنەیەک زیاد بکە بۆ پێشبینین!")
            return

        image_exts = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff")
        first_img_path = next((f for f in self.selected_files if f.lower().endswith(image_exts)), None)

        if not first_img_path:
            messagebox.showinfo("زانیاری", "پێشبینینی پێش و دوای تەنها بۆ فایلە وێنەییەکان کار دەکات.")
            return

        category = self.category_var.get()
        target_opt = self.target_format_var.get()

        if "وێنە" not in category:
            category = "✨ نوێکردنەوەی زیرەکی وێنەی کۆن (AI Restore)"
            target_opt = "چاککردنی تەواو + تیژکردن + 2x HD (Pro Restore)"

        self.status_label.configure(text="⏳ خەریکی ئامادەکردنی پێشبینینە...")
        self.update_idletasks()

        try:
            before_img = Image.open(first_img_path).convert("RGB")
            after_img = self.process_image_object(first_img_path, category, target_opt)
            self.status_label.configure(text="ئامادەیە بۆ جێبەجێکردن")
            BeforeAfterPreviewWindow(self, before_img, after_img, os.path.basename(first_img_path), self.output_dir)
        except Exception as e:
            messagebox.showerror("هەڵە", f"نەتوانرا پێشبینین بکرێتەوە:\n{str(e)}")

    def start_conversion_thread(self):
        if not self.selected_files:
            messagebox.showwarning("ئاگاداری", "تکایە سەرەتا فایلێک زیاد بکە!")
            return
        self.convert_btn.configure(state="disabled", text="⏳ خەریکی جێبەجێکردنە...")
        threading.Thread(target=self.process_all_files, daemon=True).start()

    def process_all_files(self):
        category = self.category_var.get()
        target_opt = self.target_format_var.get()
        quality = self.quality_var.get()
        total = len(self.selected_files)

        for i, input_path in enumerate(self.selected_files):
            filename = os.path.splitext(os.path.basename(input_path))[0]
            self.status_label.configure(text=f"کارکردن لەسەر ({i+1}/{total}): {os.path.basename(input_path)}")

            try:
                if "ئەپسکێڵی وێنە" in category:
                    out_file = os.path.join(self.output_dir, f"{filename}_upscaled.png")
                    res_img = self.process_image_object(input_path, category, target_opt)
                    res_img.save(out_file, quality=98)
                    self.log_message(f"🔍 ئەپسکێڵ کرا: {os.path.basename(out_file)}")

                elif "نوێکردنەوەی" in category:
                    out_file = os.path.join(self.output_dir, f"{filename}_restored.png")
                    res_img = self.process_image_object(input_path, category, target_opt)
                    res_img.save(out_file, quality=98)
                    self.log_message(f"✨ نوێکرایەوە: {os.path.basename(out_file)}")

                elif "ئەپسکێڵی ڤیدیۆ" in category:
                    out_file = os.path.join(self.output_dir, f"{filename}_upscaled.mp4")
                    self.upscale_video_ffmpeg(input_path, out_file, target_opt, quality)
                    self.log_message(f"🚀 ڤیدیۆ ئەپسکێڵ کرا: {os.path.basename(out_file)}")

                elif "وێنە" in category:
                    out_file = os.path.join(self.output_dir, f"{filename}.{target_opt}")
                    self.convert_image(input_path, out_file, target_opt, quality)
                    self.log_message(f"✅ گۆڕدرا: {os.path.basename(out_file)}")

                else:
                    out_file = os.path.join(self.output_dir, f"{filename}.{target_opt}")
                    self.convert_media_ffmpeg(input_path, out_file, target_opt, quality)
                    self.log_message(f"✅ گۆڕدرا: {os.path.basename(out_file)}")

            except Exception as e:
                self.log_message(f"❌ هەڵە لە {os.path.basename(input_path)}: {str(e)}")

            self.progress_bar.set((i + 1) / total)

        self.status_label.configure(text="تەواو بوو! هەموو فایلەکان ئامادەن.")
        self.convert_btn.configure(state="normal", text="⚡ دەستپێکردن (Start)")
        subprocess.run(["open", self.output_dir])

    def upscale_video_ffmpeg(self, input_path, output_path, res_opt, quality):
        target_height = "2160" if "4K" in res_opt else "1080"
        crf = "17" if "بەرز" in quality else "22"
        vf_filter = f"scale=-2:{target_height}:flags=lanczos,unsharp=5:5:0.8:3:3:0.4"
        cmd = [
            FFMPEG_BIN, "-y", "-i", input_path,
            "-vf", vf_filter, "-c:v", "libx264", "-crf", crf,
            "-preset", "medium", "-c:a", "copy", output_path,
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.decode("utf-8")[-200:])

    def convert_image(self, input_path, output_path, target_ext, quality):
        img = Image.open(input_path)
        if target_ext.lower() in ["jpg", "jpeg", "pdf", "bmp"]:
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
        q_val = 95 if "بەرز" in quality else (75 if "مامناوەند" in quality else 50)
        img.save(output_path, quality=q_val)

    def convert_media_ffmpeg(self, input_path, output_path, target_ext, quality):
        cmd = [FFMPEG_BIN, "-y", "-i", input_path]
        if target_ext in ["mp4", "mov", "mkv", "webm"]:
            crf = "18" if "بەرز" in quality else ("24" if "مامناوەند" in quality else "30")
            if target_ext == "webm":
                cmd.extend(["-c:v", "libvpx-vp9", "-crf", crf, "-b:v", "0"])
            else:
                cmd.extend(["-c:v", "libx264", "-crf", crf, "-preset", "fast", "-c:a", "aac"])
        elif target_ext in ["mp3", "aac", "ogg", "m4a"]:
            bitrate = "320k" if "بەرز" in quality else ("192k" if "مامناوەند" in quality else "128k")
            cmd.extend(["-vn", "-b:a", bitrate])
        elif target_ext in ["wav", "flac"]:
            cmd.extend(["-vn"])

        cmd.append(output_path)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.decode("utf-8")[-200:])


if __name__ == "__main__":
    app = UniversalProConverter()
    app.mainloop()
