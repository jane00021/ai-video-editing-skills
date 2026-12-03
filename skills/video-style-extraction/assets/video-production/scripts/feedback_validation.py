"""Validate review feedback as user requests, never as renderer commands or approval."""
import math, re

class FeedbackError(ValueError):
    pass

def validate(data, manifest):
    def require(ok, message):
        if not ok: raise FeedbackError(message)
    def number(value, low, high, label):
        require(type(value) in (int, float) and math.isfinite(value) and low <= value <= high, label)
    require(isinstance(data, dict), '反馈必须是对象')
    require(data.get('reviewId') == manifest['reviewId'] and data.get('outputSha256') == manifest['outputSha256'], '反馈属于另一版样片，请刷新页面')
    require(type(data.get('expectedRevision')) is int and data['expectedRevision'] >= 0, '反馈版本无效')
    require(data.get('scope') in ('episode', 'style-candidate'), '请选择本片修改或长期偏好候选')
    require(isinstance(data.get('notes'), str) and len(data['notes']) <= 16000, '整体意见过长或无效')
    sizes = data.get('fontSizes')
    require(isinstance(sizes, dict) and set(sizes) == set(manifest['roles']), '字号角色不完整')
    for key, size in sizes.items(): number(size, 12, 120, '字号须为12–120px')
    def styles(value):
        require(isinstance(value, dict) and set(value) <= set(manifest['roles']), '字体样式角色无效')
        bools={'bold','italic','shadowEnabled'}
        ranges={'shadowOpacity':(0,1),'shadowBlur':(0,24),'shadowX':(-20,20),'shadowY':(-20,20),'outlineWidth':(0,8),'letterSpacing':(-2,12)}
        colors={'shadowColor','outlineColor'}
        for style in value.values():
            require(isinstance(style, dict) and set(style) <= bools|set(ranges)|colors, '字体样式参数无效')
            for key,v in style.items():
                if key in bools: require(type(v) is bool, '加粗/斜体/阴影开关须为布尔值')
                elif key in ranges: number(v,*ranges[key], '阴影/描边/字距参数越界')
                else: require(isinstance(v,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',v), '阴影/描边颜色无效')
    styles(data.get('fontStyles',{}))
    segments = data.get('segments')
    require(isinstance(segments, list) and len(segments) <= 100, '最多提交100个片段')
    groups = {g['uid']:g for g in manifest['library']}; ids = set()
    for segment in segments:
        require(isinstance(segment, dict), '片段无效')
        key = segment.get('id')
        require(isinstance(key, str) and 0 < len(key) <= 120 and key not in ids, '片段ID无效或重复'); ids.add(key)
        number(segment.get('start'), 0, manifest['durationSeconds'], '片段起点无效')
        number(segment.get('end'), 0, manifest['durationSeconds'], '片段终点无效')
        require(segment['end'] > segment['start'], '片段终点必须晚于起点')
        require(isinstance(segment.get('notes'), str) and len(segment['notes']) <= 8000, '片段意见过长或无效')
        for field, kind in [('pictureGroup','picture'), ('subtitleGroup','subtitle'), ('comboGroup','combo')]:
            uid = segment.get(field, '')
            require(uid in ('', 'none') or uid in groups and groups[uid]['kind'] == kind, '动效组不存在或类型不符')
        require(not (segment.get('comboGroup') in groups and (segment.get('pictureGroup') or segment.get('subtitleGroup'))), '完整组合与独立组选择冲突，请保留其中一种方式')
        overrides = segment.get('fontSizes', {})
        require(isinstance(overrides, dict) and set(overrides) <= set(manifest['roles']), '本段字号角色无效')
        for value in overrides.values(): number(value, 12, 120, '本段字号须为12–120px')
        styles(segment.get('fontStyles',{}))
    # Project/render bindings and role colors are taken from the manifest, never from client paths.
    return {**{k:data[k] for k in ['reviewId','outputSha256','expectedRevision','scope','notes','fontSizes','segments']},'fontStyles':data.get('fontStyles',{})}
