local http = require('lux-http')
local ext_ctrl = {}

local function run_atc(cmd)
  local tmp = '/tmp/ext_atc.out'
  os.execute(string.format('lux_atc %q > %s 2>/dev/null', cmd, tmp))
  local f = io.open(tmp, 'r')
  local out = f and f:read('*a') or ''
  if f then f:close() end
  os.remove(tmp)
  return out
end

function ext_ctrl.get_telemetry()
  local temp_raw = run_atc('AT+QTEMP')
  local temps = {}
  for name, val in temp_raw:gmatch('%+QTEMP:"(.-)","(.-)"') do
    if val ~= '0' and val ~= '-273' and val ~= '-40' then
      temps[name] = tonumber(val) or val
    end
  end
  local hpue = run_atc('AT+QPC1DOT5?'):match('%+QPC1DOT5:%s*(%d+)') or '0'
  local gps_st = run_atc('AT+QGPS?'):match('%+QGPS:%s*(%d+)') or '0'
  local gps_loc = ''
  if gps_st == '1' then
    gps_loc = run_atc('AT+QGPSLOC=2'):match('%+QGPSLOC:%s*([^\r\n]+)') or 'Searching...'
  end
  local mode = run_atc('AT+QNWPREFCFG="mode_pref"'):match('"mode_pref",([^\r\n]+)') or ''
  local nr_band = run_atc('AT+QNWPREFCFG="nr5g_band"'):match('"nr5g_band",([^\r\n]+)') or ''
  local lte_band = run_atc('AT+QNWPREFCFG="lte_band"'):match('"lte_band",([^\r\n]+)') or ''
  local lock5g = run_atc('AT+QNWLOCK="common/5g"'):match('%+QNWLOCK:%s*([^\r\n]+)') or ''
  http:status(200):json({
    temps = temps,
    hpue = hpue,
    gps_enabled = (gps_st == '1'),
    gps_loc = gps_loc,
    mode_pref = mode,
    nr5g_band = nr_band,
    lte_band = lte_band,
    cell_lock_5g = lock5g
  })
end

function ext_ctrl.set_radio()
  local body = http.parse_body()
  local res = {}
  if body.mode_pref and body.mode_pref ~= '' then
    res.mode = run_atc('AT+QNWPREFCFG="mode_pref",' .. tostring(body.mode_pref):gsub('[^%w:]', ''))
  end
  if body.nr5g_band and body.nr5g_band ~= '' then
    res.nr5g = run_atc('AT+QNWPREFCFG="nr5g_band",' .. tostring(body.nr5g_band):gsub('[^%d:]', ''))
  end
  if body.lte_band and body.lte_band ~= '' then
    res.lte = run_atc('AT+QNWPREFCFG="lte_band",' .. tostring(body.lte_band):gsub('[^%d:]', ''))
  end
  if body.hpue ~= nil then
    res.hpue = run_atc('AT+QPC1DOT5=' .. (body.hpue and '1' or '0'))
  end
  if body.gps ~= nil then
    res.gps = run_atc('AT+QGPS=' .. (body.gps and '1' or '0'))
  end
  if body.cell_lock_5g then
    if body.cell_lock_5g == 'unlock' then
      res.lock = run_atc('AT+QNWLOCK="common/5g",0')
    else
      local clean = tostring(body.cell_lock_5g):gsub('[^%d,]', '')
      res.lock = run_atc('AT+QNWLOCK="common/5g",' .. clean)
    end
  end
  http:status(200):json({ result = 'SUCCESS', detail = res })
end

return ext_ctrl
