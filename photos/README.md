# 演示照片放这里

命名建议与人员编号一致：

```
photos/
├─ P001.jpg        # 张三的底库照
├─ P001_2.jpg      # 张三的第二张照片，用于验证同人距离
├─ P002.jpg
└─ stranger.jpg    # 未登记人员，用于验证“未查询到”
```

要求：正面、光线均匀、脸部至少 160×160 像素，单人。

录入与验证：

```powershell
python scripts/load_face.py P001 photos/P001.jpg
python scripts/verify_match.py photos/P001_2.jpg
python scripts/verify_match.py photos/stranger.jpg
```
