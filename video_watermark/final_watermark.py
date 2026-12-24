"""
基于DWT-DCT-SVD的视频鲁棒水印算法
"""
import numpy as np
import cv2
import pywt
from scipy.fftpack import dct, idct


class FinalVideoWatermark:
    """
    基于DWT-DCT-SVD的视频鲁棒水印系统

    算法流程：
      嵌入：BGR→YUV(Y通道) → Haar DWT → 分块DCT → SVD分解
            → 修改最大奇异值 S[0]=S[0]*(1+α*w) → 逆DCT → 逆DWT
      提取：同步标志检测 → DWT→DCT→SVD → 反算水印值
            → Arnold逆置乱 → 多帧融合 → 二维码结构矫正

    参数:
        alpha: 嵌入强度因子，越大鲁棒性越好但透明性降低
        block_size: DCT分块尺寸（默认8×8）
        k: 水印子图数量（默认4，将二维码分为4个子图）
    """

    # 固定同步标志符，用于水印帧检测（模块1）
    SYNC_PATTERN = "101010"

    def __init__(self, alpha=0.1, block_size=8, k=4):
        self.alpha = alpha          # 嵌入强度
        self.block_size = block_size  # DCT分块大小
        self.k = k                  # 子图数量
        self.frame_data = {}        # 存储每帧嵌入元数据（帧号→参数映射）
        self.qr_subimages = None    # 预处理后的二维码子图列表
        self.original_U = {}        # 原始SVD正交矩阵U（提取时需要）
        self.original_V = {}        # 原始SVD正交矩阵V（提取时需要）
        self.original_S = {}        # 原始SVD奇异值S（提取时需要）
        self.watermark_shape = None # 原始水印尺寸

    def _dct2(self, block):
        """二维DCT变换（正交归一化），将空域信号转换到频域"""
        return dct(dct(block.T, norm='ortho').T, norm='ortho')

    def _idct2(self, block):
        """二维DCT逆变换，将频域信号恢复到空域"""
        return idct(idct(block.T, norm='ortho').T, norm='ortho')

    def _arnold_transform(self, img, iterations=1):
        """
        Arnold置乱变换（猫映射），用于打乱水印像素位置以增强安全性。
        变换公式: [new_i, new_j] = [[1,1],[1,2]] * [i, j] mod N
        Arnold变换要求方阵，非方阵自动补零到方阵。

        参数:
            img: 输入图像（非方阵自动补零）
            iterations: 迭代次数，次数越多置乱程度越高
        """
        h, w = img.shape[:2]
        if h != w:
            size = max(h, w)
            padded = np.zeros((size, size), dtype=img.dtype)
            padded[:h, :w] = img if len(img.shape) == 2 else img[:,:,0]
            img = padded
            h = w = size

        result = img.copy()
        for _ in range(iterations):
            temp = np.zeros_like(result)
            for i in range(h):
                for j in range(w):
                    new_i = (i + j) % h
                    new_j = (i + 2*j) % w
                    temp[new_i, new_j] = result[i, j]
            result = temp
        return result

    def _inverse_arnold_transform(self, img, iterations=1, pad_size=None):
        """
        Arnold逆置乱变换，用于恢复被置乱的水印像素位置。
        逆变换公式: [new_i, new_j] = [[2,-1],[-1,1]] * [i, j] mod N

        参数:
            img: 置乱后的图像
            iterations: 逆迭代次数，须与正变换次数一致
            pad_size: 正变换时的方阵尺寸，用于将矩形提取结果补零到同样方阵再逆变换
        """
        h, w = img.shape[:2]
        orig_h, orig_w = h, w

        # 补零到与正变换相同的方阵尺寸，确保逆变换维度一致
        if pad_size is not None and (h != pad_size or w != pad_size):
            padded = np.zeros((pad_size, pad_size), dtype=img.dtype)
            padded[:h, :w] = img
            img = padded
            h = w = pad_size
        elif h != w:
            size = max(h, w)
            padded = np.zeros((size, size), dtype=img.dtype)
            padded[:h, :w] = img
            img = padded
            h = w = size

        result = img.copy()
        for _ in range(iterations):
            temp = np.zeros_like(result)
            for i in range(h):
                for j in range(w):
                    new_i = (2*i - j) % h
                    new_j = (-i + j) % w
                    temp[new_i, new_j] = result[i, j]
            result = temp
        return result[:orig_h, :orig_w]

    def _int_to_bits(self, n, length=10):
        """将整数转为固定长度的二进制字符串（用于帧号编码）"""
        return format(n, f'0{length}b')

    def _bits_to_int(self, bits):
        """将二进制字符串转回整数（用于帧号解码）"""
        return int(bits, 2)

    def _embed_lsb(self, block, bits):
        """
        LSB（最低有效位）嵌入，将比特信息写入块像素的最低位。
        用于嵌入同步标志符和帧号信息。
        """
        flat = block.flatten().astype(np.int32)
        for i, bit in enumerate(bits):
            if i < len(flat):
                flat[i] = (flat[i] & 0xFE) | int(bit)
        return flat.reshape(block.shape).astype(np.float64)

    def _extract_lsb(self, block, length):
        """
        LSB提取，从块像素的最低位读取比特信息。
        用于提取同步标志符和帧号信息。
        """
        flat = block.flatten().astype(np.int32)
        bits = ""
        for i in range(min(length, len(flat))):
            bits += str(flat[i] & 1)
        return bits

    def preprocess_watermark(self, watermark, target_dim=None):
        """
        水印预处理：将二维码水印图像分割为4个子图。
        周期性冗余嵌入时，每帧嵌入一个子图，4帧为一个完整周期。
        分割方式：左上、右上、左下、右下四象限。

        参数:
            watermark: 原始水印图像
            target_dim: 若提供，每个子图都 resize 为 target_dim×target_dim 方阵，
                        用于与 DWT-block 嵌入通道容量完全对齐，
                        消除嵌入端的下采样与提取端上采样的双重信息损失。
        """
        h, w = watermark.shape[:2]
        h2, w2 = h // 2, w // 2

        subimages = [
            watermark[0:h2, 0:w2],      # 子图0：左上
            watermark[0:h2, w2:w],      # 子图1：右上
            watermark[h2:h, 0:w2],      # 子图2：左下
            watermark[h2:h, w2:w],      # 子图3：右下
        ]

        # 子图尺寸与嵌入通道容量对齐（target_dim = embed_dim）
        if target_dim is not None and target_dim > 0:
            subimages = [cv2.resize(s, (target_dim, target_dim),
                                    interpolation=cv2.INTER_NEAREST)
                         for s in subimages]

        self.qr_subimages = subimages
        self.watermark_shape = watermark.shape
        self.original_watermark = watermark.copy()
        self.target_dim = target_dim

        # 自动检测QR码版本：通过分析二值图像的模块结构
        self.qr_version = self._detect_qr_version(watermark)
        self.qr_border = 2  # qrcode库默认border

        # 存储原始QR码结构像素mask和值，用于提取后的精确矫正
        self._build_structure_mask(watermark)
        return subimages

    def _build_structure_mask(self, watermark):
        """从原始QR码图像中提取结构像素（码眼、定时、对齐）的位置和值"""
        h, w = watermark.shape[:2]
        qr_version = self.qr_version
        qr_border = self.qr_border
        data_modules = 17 + qr_version * 4
        total_modules = data_modules + qr_border * 2

        # 构建模块级别的结构mask（哪些模块是结构性的）
        struct_mask = np.zeros((total_modules, total_modules), dtype=bool)
        struct_vals = np.zeros((total_modules, total_modules), dtype=np.uint8)

        # 码眼 (Finder Pattern) 7×7 + 1列分隔符
        finder_pattern = [
            [0,0,0,0,0,0,0],
            [0,255,255,255,255,255,0],
            [0,255,0,0,0,255,0],
            [0,255,0,0,0,255,0],
            [0,255,0,0,0,255,0],
            [0,255,255,255,255,255,0],
            [0,0,0,0,0,0,0],
        ]
        finder_origins = [(0, 0), (0, data_modules - 7), (data_modules - 7, 0)]
        for fr, fc in finder_origins:
            for dr in range(7):
                for dc in range(7):
                    mr, mc = qr_border + fr + dr, qr_border + fc + dc
                    struct_mask[mr, mc] = True
                    struct_vals[mr, mc] = finder_pattern[dr][dc]
            # 分隔符（码眼周围一圈白色）
            for dr in range(-1, 8):
                for dc in range(-1, 8):
                    if 0 <= dr < 7 and 0 <= dc < 7:
                        continue  # 码眼内部已处理
                    mr, mc = qr_border + fr + dr, qr_border + fc + dc
                    if 0 <= mr < total_modules and 0 <= mc < total_modules:
                        struct_mask[mr, mc] = True
                        struct_vals[mr, mc] = 255

        # 定时图案 (Timing Pattern)
        for i in range(8, data_modules - 8):
            color = 0 if i % 2 == 0 else 255
            mr_h, mc_h = qr_border + 6, qr_border + i
            struct_mask[mr_h, mc_h] = True
            struct_vals[mr_h, mc_h] = color
            mr_v, mc_v = qr_border + i, qr_border + 6
            struct_mask[mr_v, mc_v] = True
            struct_vals[mr_v, mc_v] = color

        # 对齐图案 (Alignment Pattern)
        if qr_version >= 2:
            align_positions = {
                2: [6,18], 3: [6,22], 4: [6,26], 5: [6,30],
                6: [6,34], 7: [6,22,38], 8: [6,24,42], 9: [6,26,46], 10: [6,28,50],
            }
            positions = align_positions.get(qr_version, [6, data_modules - 7])
            align_pat = [[0,0,0,0,0],[0,255,255,255,0],[0,255,0,255,0],[0,255,255,255,0],[0,0,0,0,0]]
            for r in positions:
                for c in positions:
                    if r <= 8 and c <= 8: continue
                    if r <= 8 and c >= data_modules - 8: continue
                    if r >= data_modules - 8 and c <= 8: continue
                    for dr in range(5):
                        for dc in range(5):
                            mr = qr_border + r + dr - 2
                            mc = qr_border + c + dc - 2
                            if 0 <= mr < total_modules and 0 <= mc < total_modules:
                                struct_mask[mr, mc] = True
                                struct_vals[mr, mc] = align_pat[dr][dc]

        # 将模块级mask转换为像素级mask（使用与NEAREST resize相同的映射）
        # 直接从原始水印图像读取像素值，确保与原图完全一致
        self.qr_struct_mask = np.zeros((h, w), dtype=bool)
        self.qr_struct_vals = np.zeros((h, w), dtype=np.uint8)
        for mr in range(total_modules):
            for mc in range(total_modules):
                if struct_mask[mr, mc]:
                    py1 = int(mr * h / total_modules)
                    py2 = int((mr + 1) * h / total_modules)
                    px1 = int(mc * w / total_modules)
                    px2 = int((mc + 1) * w / total_modules)
                    self.qr_struct_mask[py1:py2, px1:px2] = True
                    # 使用原始图像的实际像素值，而非计算值
                    self.qr_struct_vals[py1:py2, px1:px2] = watermark[py1:py2, px1:px2]

    def _detect_qr_version(self, qr_image):
        """通过图像尺寸和模块结构自动检测QR码版本"""
        h, w = qr_image.shape[:2]
        # 尝试不同版本，找最佳匹配
        best_version = 2
        best_score = -1
        for ver in range(1, 11):
            data_modules = 17 + ver * 4
            total_modules = data_modules + 4  # border=2 each side
            module_size = h / total_modules
            if module_size < 1:
                continue
            # 检查左上角码眼：前7个模块应为黑色行
            # 第一行全黑（码眼外框顶部）
            row0_end = int(round((2 + 7) * module_size))
            row0_start = int(round(2 * module_size))
            if row0_end > h:
                continue
            top_row = qr_image[row0_start, row0_start:row0_end]
            black_ratio = np.sum(top_row < 128) / max(len(top_row), 1)
            # 第二行：黑-白白白白白-黑
            r1 = int(round((2 + 1) * module_size))
            c_w_start = int(round((2 + 1) * module_size))
            c_w_end = int(round((2 + 6) * module_size))
            if r1 < h and c_w_end <= w:
                inner = qr_image[r1, c_w_start:c_w_end]
                white_ratio = np.sum(inner > 128) / max(len(inner), 1)
            else:
                white_ratio = 0
            score = black_ratio + white_ratio
            if score > best_score:
                best_score = score
                best_version = ver
        return best_version

    def get_embed_frames(self, total_frames, interval=4, embed_ratio=0.25):
        """
        计算水印嵌入帧序列（稀疏周期性冗余嵌入）。

        每个嵌入周期包含4帧（对应4个子图），周期之间间隔 gap 帧不嵌入，
        以降低对画质的影响。embed_ratio 控制嵌入帧占总帧数的比例。

        参数:
            total_frames: 视频总帧数
            interval: 兼容旧参数（当 embed_ratio 未指定时回退使用）
            embed_ratio: 嵌入帧占总帧数的比例，默认0.25（约25%帧嵌入水印）
                         取值范围 [0.1, 1.0]，越小画质越好但冗余度越低
        返回:
            [(frame_id, subimage_id, round_id), ...] 嵌入帧列表
        """
        embed_ratio = max(0.1, min(1.0, embed_ratio))

        # 每个周期4帧，根据 embed_ratio 计算周期间距
        # cycle_length = 4 / embed_ratio，即每 cycle_length 帧嵌入4帧
        cycle_length = max(4, int(round(4 / embed_ratio)))

        embed_frames = []
        round_id = 0
        frame_id = 0

        while frame_id + 3 < total_frames:
            for j in range(4):
                embed_frames.append((frame_id + j, j, round_id))
            round_id += 1
            frame_id += cycle_length

        return embed_frames

    def embed_frame(self, frame, watermark, frame_id, subimage_id=None):
        """
        单帧水印嵌入（核心嵌入算法）。

        流程：
          1. BGR→YUV，提取Y亮度通道
          2. 对Y通道做一层Haar DWT，得到低频子带LL
          3. 将LL划分为 block_size×block_size 的非重叠块
          4. 第一列块（j=0）：用LSB嵌入同步标志符P + 帧号（模块1支持）
          5. 其余块（j>0）：DCT→SVD→修改最大奇异值 S[0]=S[0]*(1+α*w)→逆重构
          6. 逆DWT恢复Y通道，转回BGR

        参数:
            frame: 原始BGR视频帧
            watermark: 水印图像（灰度）
            frame_id: 当前帧编号
            subimage_id: 子图编号（0-3），指定嵌入哪个子图
        """
        if self.qr_subimages is None:
            self.preprocess_watermark(watermark)

        # 选择要嵌入的子图
        if subimage_id is not None and self.qr_subimages is not None:
            wm = self.qr_subimages[subimage_id]
        else:
            wm = watermark

        # 步骤1：颜色空间转换，提取亮度通道Y
        yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV)
        y = yuv[:, :, 0].astype(np.float64)

        # 步骤2：一层Haar DWT变换，分离低频子带LL
        LL, (LH, HL, HH) = pywt.dwt2(y, 'haar')

        # 步骤3：将LL划分为非重叠块
        h, w = LL.shape
        bs = self.block_size
        num_h = h // bs
        num_w = w // bs

        # 嵌入主区域尺寸：取 "实际容量" 与 "子图原始方阵尺寸" 的最小值。
        # 当容量足够时，直接使用子图原尺寸作为主区域，全程零重采样；
        # 否则回退到容量极限，接受下采样损失。
        max_embed_dim = min(num_h, num_w - 1)
        sub_dim = min(wm.shape[0], wm.shape[1])  # 子图通常为方阵
        embed_dim = min(max_embed_dim, sub_dim)

        if wm.shape[:2] == (embed_dim, embed_dim):
            wm_resized = wm.astype(np.float64)
        else:
            wm_resized = cv2.resize(wm.astype(np.float64), (embed_dim, embed_dim),
                                    interpolation=cv2.INTER_NEAREST)
        wm_norm = wm_resized / 255.0

        # 构造同步比特串：同步标志符(6bit) + 帧号(10bit)
        sync_bits = self.SYNC_PATTERN + self._int_to_bits(frame_id, 10)

        # Arnold置乱：以帧号为种子决定迭代次数，增强安全性
        arnold_iter = (frame_id % 5) + 1
        wm_scrambled = self._arnold_transform(wm_norm, arnold_iter)

        # 保存嵌入元数据，提取时需要
        self.frame_data[frame_id] = {
            'subimage_id': subimage_id,
            'arnold_iter': arnold_iter,
            'num_h': num_h,
            'num_w': num_w,
            'wm_shape': wm.shape,
            'embed_dim': embed_dim,
        }
        self.original_S[frame_id] = []
        self.original_U[frame_id] = []
        self.original_V[frame_id] = []

        for i in range(num_h):
            for j in range(num_w):
                y1, y2 = i * bs, (i + 1) * bs
                x1, x2 = j * bs, (j + 1) * bs
                block = LL[y1:y2, x1:x2].copy()

                if j == 0:
                    # 步骤4：第一列同步块，每块嵌入1bit（前16块嵌入同步标志+帧号）
                    if i < len(sync_bits):
                        block = self._embed_lsb(block, sync_bits[i])
                else:
                    # 步骤5：所有信息块，DCT→SVD→修改奇异值→逆重构
                    dct_block = self._dct2(block)
                    U, S, Vt = np.linalg.svd(dct_block, full_matrices=False)

                    # 主区域(embed_dim×embed_dim)：保存SVD并用完整alpha嵌入
                    is_primary = (i < embed_dim and (j - 1) < embed_dim)
                    if is_primary:
                        self.original_S[frame_id].append(S.copy())
                        self.original_U[frame_id].append(U.copy())
                        self.original_V[frame_id].append(Vt.copy())

                    # 模运算铺满所有块，消除视觉分界线
                    wm_val = wm_scrambled[i % embed_dim, (j - 1) % embed_dim]

                    # 核心嵌入公式：S'[0] = S[0] * (1 + α * w)
                    S[0] = S[0] * (1 + self.alpha * wm_val)

                    # 逆SVD→逆DCT重构
                    dct_new = np.dot(U * S, Vt)
                    block = self._idct2(dct_new)

                LL[y1:y2, x1:x2] = block

        # 步骤6：逆DWT恢复Y通道，转回BGR色彩空间
        y_new = pywt.idwt2((LL, (LH, HL, HH)), 'haar')
        y_new = y_new[:y.shape[0], :y.shape[1]]
        y_new = np.clip(y_new, 0, 255).astype(np.uint8)

        # 步骤7：在空间域Y通道像素中嵌入同步标志（LSB），
        # 避免DWT/IDWT浮点round-trip导致LSB丢失
        for i in range(min(len(sync_bits), 16)):
            y_new[0, i] = (int(y_new[0, i]) & 0xFE) | int(sync_bits[i])

        yuv[:, :, 0] = y_new
        return cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR)

    def check_watermark_frame(self, frame):
        """
        模块1：水印帧判断。
        从帧的LL子带第一列同步块中提取LSB比特，
        检测是否包含有效同步标志符P，若匹配则解码帧号。

        返回:
            (True, frame_id): 检测到同步标志，返回帧号
            (False, -1): 未检测到同步标志（可能遭受结构性攻击）
        """
        yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV)
        y = yuv[:, :, 0]  # uint8空间域

        # 直接从Y通道空间域像素LSB提取同步标志（与嵌入时对应）
        extracted_bits = ""
        for i in range(min(y.shape[1], 16)):
            extracted_bits += str(int(y[0, i]) & 1)

        # 前6位与固定同步标志符P对比
        if extracted_bits[:6] == self.SYNC_PATTERN:
            # 后10位为帧号编码
            frame_id = self._bits_to_int(extracted_bits[6:16])
            return True, frame_id

        return False, -1

    def extract_frame(self, frame, frame_id):
        """
        模块2：从单帧中提取二维码子图。

        流程：
          1. BGR→YUV，提取Y通道
          2. DWT变换得LL子带
          3. 对信息块做DCT→SVD分解，提取最大奇异值S'[0]
          4. 结合原始奇异值S[0]，反算水印值：w = (S'[0]/S[0] - 1) / α
          5. Arnold逆置乱恢复子图像素位置
          6. 缩放还原至原始子图尺寸

        参数:
            frame: 含水印的BGR视频帧
            frame_id: 帧编号（用于查找对应的原始SVD数据）
        返回:
            提取的水印子图（灰度图），或None
        """
        if frame_id not in self.frame_data:
            return None

        data = self.frame_data[frame_id]
        num_h = data['num_h']
        num_w = data['num_w']
        wm_shape = data['wm_shape']
        arnold_iter = data['arnold_iter']
        embed_dim = data.get('embed_dim', min(num_h, num_w - 1))

        # 步骤1-2：YUV转换 + DWT变换
        yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV)
        y = yuv[:, :, 0].astype(np.float64)

        LL, _ = pywt.dwt2(y, 'haar')

        bs = self.block_size
        extracted = []
        idx = 0

        # 步骤3-4：从主区域(embed_dim×embed_dim)的信息块提取水印值
        for i in range(embed_dim):
            for j in range(1, embed_dim + 1):
                if idx >= len(self.original_S[frame_id]):
                    break

                y1, y2 = i * bs, (i + 1) * bs
                x1, x2 = j * bs, (j + 1) * bs
                block = LL[y1:y2, x1:x2]

                # DCT→SVD，提取当前最大奇异值S'[0]
                dct_block = self._dct2(block)
                _, S, _ = np.linalg.svd(dct_block, full_matrices=False)

                # 核心提取公式：w = (S'[0] / S_orig[0] - 1) / α
                S_orig = self.original_S[frame_id][idx][0]
                if S_orig > 0:
                    wm_val = (S[0] / S_orig - 1) / self.alpha
                else:
                    wm_val = 0

                wm_val = np.clip(wm_val, 0, 1)
                extracted.append(wm_val)
                idx += 1

        # 重组为方阵
        target_size = (embed_dim, embed_dim)
        if len(extracted) >= target_size[0] * target_size[1]:
            extracted_arr = np.array(extracted[:target_size[0] * target_size[1]])
            extracted_arr = extracted_arr.reshape(target_size)
        else:
            extracted_arr = np.zeros(target_size)
            extracted_arr.flat[:len(extracted)] = extracted

        # 步骤5：Arnold逆置乱恢复像素位置（方阵，完美可逆）
        extracted_arr = self._inverse_arnold_transform(extracted_arr, arnold_iter)

        # 步骤6：缩放还原至原始子图尺寸
        extracted_img = cv2.resize(extracted_arr, (wm_shape[1], wm_shape[0]),
                                   interpolation=cv2.INTER_NEAREST)
        extracted_img = (extracted_img * 255).astype(np.uint8)

        return extracted_img

    def embed_video(self, video_path, output_path, watermark, interval=4, embed_ratio=0.25):
        """
        视频级水印嵌入：遍历所有帧，按稀疏周期性冗余策略嵌入水印子图。

        参数:
            video_path: 输入视频路径
            output_path: 输出含水印视频路径
            watermark: 水印图像（灰度二维码）
            interval: 兼容旧参数
            embed_ratio: 嵌入帧比例（0.1~1.0），默认0.25
        返回:
            实际嵌入的帧数
        """
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # 评估嵌入通道容量；若小于子图原方阵尺寸，preprocess 时下采到容量
        # 以避免 embed_frame 里临时 resize；否则子图保持原尺寸，主区域=子图尺寸，
        # 嵌入-提取-重建全程零重采样
        ll_h = h // 2
        ll_w = w // 2
        bs = self.block_size
        max_embed_dim = min(ll_h // bs, ll_w // bs - 1)
        sub_dim_natural = min(watermark.shape[:2]) // 2
        if max_embed_dim < sub_dim_natural:
            self.preprocess_watermark(watermark, target_dim=max_embed_dim)
            print(f"视频: {w}x{h}, {fps:.1f}fps, {total}帧 "
                  f"(容量 {max_embed_dim}<{sub_dim_natural}，子图下采至 {max_embed_dim})")
        else:
            self.preprocess_watermark(watermark)
            print(f"视频: {w}x{h}, {fps:.1f}fps, {total}帧 "
                  f"(容量 {max_embed_dim}≥{sub_dim_natural}，零重采样)")

        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (w, h))

        embed_list = self.get_embed_frames(total, interval, embed_ratio)
        embed_dict = {item[0]: (item[1], item[2]) for item in embed_list}

        idx = 0
        embed_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if idx in embed_dict:
                subimage_id, round_id = embed_dict[idx]
                frame = self.embed_frame(frame, watermark, idx, subimage_id)
                embed_count += 1

            out.write(frame)
            idx += 1

            if idx % 50 == 0:
                print(f"  进度: {idx}/{total} ({100*idx/total:.0f}%)")

        cap.release()
        out.release()

        print(f"嵌入完成: {embed_count}帧")
        return embed_count

    def extract_video(self, video_path, interval=4):
        """
        从视频中提取水印。
        优先通过同步标志位检测水印帧（模块1），
        若同步检测失败则降级为按 interval 帧周期提取。
        """
        cap = cv2.VideoCapture(video_path)
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        extracted_subimages = {0: [], 1: [], 2: [], 3: []}
        idx = 0
        sync_detected_count = 0
        fallback_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # 模块1：通过同步标志位检测水印帧
            is_wm_frame, detected_frame_id = self.check_watermark_frame(frame)

            if is_wm_frame and detected_frame_id in self.frame_data:
                # 同步检测成功，使用检测到的帧号提取
                wm = self.extract_frame(frame, detected_frame_id)
                if wm is not None:
                    subimage_id = self.frame_data[detected_frame_id].get('subimage_id', detected_frame_id % 4)
                    if subimage_id is not None:
                        extracted_subimages[subimage_id].append(wm)
                sync_detected_count += 1
            elif idx in self.frame_data:
                # 降级回退：同步标志未识别（可能遭受结构性攻击），
                # 按已知嵌入位置（k帧周期）尝试提取
                wm = self.extract_frame(frame, idx)
                if wm is not None:
                    subimage_id = self.frame_data[idx].get('subimage_id', idx % 4)
                    if subimage_id is not None:
                        extracted_subimages[subimage_id].append(wm)
                fallback_count += 1

            idx += 1

        cap.release()

        print(f"提取完成: 同步检测 {sync_detected_count} 帧, 降级回退 {fallback_count} 帧")

        return self.reconstruct_watermark(extracted_subimages)

    def reconstruct_watermark(self, extracted_subimages):
        """
        模块3前半部分：多帧融合重建水印。
        对同一子图的多次提取结果取像素平均值，
        ≥128判为白色(255)，<128判为黑色(0)，实现二值化去噪。
        然后将4个子图拼接重组为完整二维码图像，并进行结构矫正。

        参数:
            extracted_subimages: {0:[], 1:[], 2:[], 3:[]} 各子图提取结果列表
        返回:
            矫正后的完整水印图像
        """
        if self.watermark_shape is None:
            return None

        h, w = self.watermark_shape[:2]
        h2, w2 = h // 2, w // 2

        # 推断每个子图的实际尺寸：优先使用已对齐的 target_dim（零重采样路径）
        if getattr(self, 'target_dim', None):
            td = self.target_dim
            sub_shape = (td, td)
        else:
            sub_shape = (h2, w2)

        # 多帧融合：对每个子图的多次提取结果取平均后二值化
        fused_subimages = []
        for i in range(4):
            if extracted_subimages[i]:
                stacked = np.stack(extracted_subimages[i], axis=0).astype(np.float64)
                averaged = np.mean(stacked, axis=0)
                # 二值化：使用Otsu自适应阈值，补偿编解码器引入的系统性偏移
                avg_u8 = np.clip(averaged, 0, 255).astype(np.uint8)
                _, binary = cv2.threshold(avg_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                fused_subimages.append(binary)
            else:
                fused_subimages.append(np.zeros(sub_shape, dtype=np.uint8))

        # 先拼 2·sub × 2·sub 完整二值矩阵，再缩放到原水印尺寸。
        # 当两者尺寸不一致时（通常 2·sub < watermark），NEAREST 会因整数取整错位；
        # 改用 LANCZOS4 抗锯齿缩放后再 Otsu 二值化，让模块边界由多像素加权决定，
        # 对齐误差显著减小。
        sh = sub_shape[0]
        sw = sub_shape[1]
        combined = np.zeros((2 * sh, 2 * sw), dtype=np.uint8)
        combined[0:sh, 0:sw] = fused_subimages[0]
        combined[0:sh, sw:2*sw] = fused_subimages[1]
        combined[sh:2*sh, 0:sw] = fused_subimages[2]
        combined[sh:2*sh, sw:2*sw] = fused_subimages[3]

        if combined.shape == (h, w):
            result = combined
        elif getattr(self, 'qr_version', None):
            # QR 模块网格重采样：在提取图和原水印尺寸之间，
            # 按已知的 QR 模块结构(total_modules)建立共同参考网格，
            # 每个模块对提取图相应区域像素投票得到二值模块值，
            # 再把模块网格映射回原水印分辨率。完全绕开像素级 resize 错位。
            tm = self.qr_version * 4 + 17 + self.qr_border * 2
            ch, cw = combined.shape
            mod_mat = np.zeros((tm, tm), dtype=np.uint8)
            for mr in range(tm):
                y1 = int(mr * ch / tm)
                y2 = int((mr + 1) * ch / tm)
                for mc in range(tm):
                    x1 = int(mc * cw / tm)
                    x2 = int((mc + 1) * cw / tm)
                    region = combined[y1:y2, x1:x2]
                    mod_mat[mr, mc] = 255 if region.size and np.mean(region) >= 128 else 0

            # 用 PIL NEAREST 把模块矩阵放回原水印尺寸。
            # 与 qrcode 库生成水印时的 PIL NEAREST 管道完全一致，
            # 确保提取图的模块网格边界与输入水印像素级对齐。
            from PIL import Image
            pil = Image.fromarray(mod_mat, mode='L')
            pil = pil.resize((w, h), Image.Resampling.NEAREST)
            result = np.array(pil)
        else:
            upsampled = cv2.resize(combined, (w, h), interpolation=cv2.INTER_LANCZOS4)
            _, result = cv2.threshold(upsampled, 0, 255,
                                      cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # 模块3后半部分：二维码结构特征矫正
        result = self.correct_qr_structure(result)

        return result

    def correct_qr_structure(self, qr_image):
        """
        模块3后半部分：二维码结构特征矫正。
        根据QR码规范，强制修复三大定位特征：
          1. 码眼(Finder Pattern)：左上、右上、左下三个7×7定位图案
          2. 定时图案(Timing Pattern)：连接码眼的黑白交替线
          3. 对齐图案(Alignment Pattern)：版本≥2时的5×5对齐标记

        参数:
            qr_image: 融合后的二维码灰度图像
        返回:
            结构矫正后的二维码图像
        """
        h, w = qr_image.shape[:2]
        result = qr_image.copy()

        # 使用预处理时存储的结构像素mask进行精确矫正
        if hasattr(self, 'qr_struct_mask') and self.qr_struct_mask is not None:
            mask = self.qr_struct_mask
            vals = self.qr_struct_vals
            if mask.shape == result.shape:
                result[mask] = vals[mask]
                return result

        # 回退：无mask时直接返回原图
        return result

    def _draw_finder_pattern(self, img, x, y, module_size):
        """绘制7×7码眼定位图案：外黑框→内白框→中心黑块"""
        h, w = img.shape[:2]
        ms = module_size

        x = max(0, min(x, w - 7*ms))
        y = max(0, min(y, h - 7*ms))

        img[y:y+7*ms, x:x+7*ms] = 0
        img[y+ms:y+6*ms, x+ms:x+6*ms] = 255
        img[y+ms:y+6*ms, x+ms:x+2*ms] = 0
        img[y+ms:y+6*ms, x+5*ms:x+6*ms] = 0
        img[y+ms:y+2*ms, x+ms:x+6*ms] = 0
        img[y+5*ms:y+6*ms, x+ms:x+6*ms] = 0
        img[y+2*ms:y+5*ms, x+2*ms:x+5*ms] = 0
        img[y+2*ms:y+5*ms, x+2*ms:x+3*ms] = 255
        img[y+2*ms:y+5*ms, x+4*ms:x+5*ms] = 255
        img[y+2*ms:y+3*ms, x+2*ms:x+5*ms] = 255
        img[y+4*ms:y+5*ms, x+2*ms:x+5*ms] = 255
        img[y+3*ms:y+4*ms, x+3*ms:x+4*ms] = 0

        return img

    def _draw_alignment_pattern(self, img, x, y, module_size):
        """绘制5×5对齐图案：外黑框→内白框→中心黑点"""
        h, w = img.shape[:2]
        ms = module_size

        if x + 5*ms > w or y + 5*ms > h:
            return img

        img[y:y+5*ms, x:x+5*ms] = 0
        img[y+ms:y+4*ms, x+ms:x+4*ms] = 255
        img[y+2*ms:y+3*ms, x+2*ms:x+3*ms] = 0

        return img

    def detect_keyframes(self, video_path, threshold=30):
        """帧间差分法检测关键帧，差值低于阈值视为稳定帧"""
        cap = cv2.VideoCapture(video_path)

        keyframes = []
        prev_frame = None
        idx = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            if prev_frame is not None:
                diff = cv2.absdiff(gray, prev_frame)
                mean_diff = np.mean(diff)

                if mean_diff < threshold:
                    keyframes.append(idx)
            else:
                keyframes.append(idx)

            prev_frame = gray
            idx += 1

        cap.release()
        return keyframes


def calc_psnr(img1, img2):
    """
    计算峰值信噪比PSNR（dB），衡量水印嵌入的透明性。
    PSNR越高表示含水印图像与原图差异越小。
    公式：PSNR = 10 * log10(255^2 / MSE)
    """
    mse = np.mean((img1.astype(float) - img2.astype(float)) ** 2)
    if mse == 0:
        return float('inf')
    return 10 * np.log10(255**2 / mse)


def calc_nc(img1, img2):
    """
    计算归一化相关系数NC，衡量提取水印与原始水印的相似度。
    先二值化（≥128为1，否则为0），再计算匹配率。
    NC=1表示完全匹配，≥0.8为通过，≥0.95为优秀。
    """
    b1 = (img1 >= 128).flatten().astype(float)
    b2 = (img2 >= 128).flatten().astype(float)
    match_rate = np.sum(b1 == b2) / len(b1)
    return match_rate


if __name__ == "__main__":
    import qrcode
    from PIL import Image

    qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data("Test")
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    watermark = np.array(img.convert('L').resize((128, 128)))

    frame = np.random.randint(50, 200, (720, 1280, 3), dtype=np.uint8)

    print("单帧测试:")
    for alpha in [0.05, 0.1, 0.15]:
        wm_sys = FinalVideoWatermark(alpha=alpha)
        wm_frame = wm_sys.embed_frame(frame, watermark, 0)
        psnr = calc_psnr(frame, wm_frame)
        extracted = wm_sys.extract_frame(wm_frame, 0)
        nc = calc_nc(watermark, extracted) if extracted is not None else 0
        print(f"  alpha={alpha}: PSNR={psnr:.2f}dB, NC={nc:.4f}")
