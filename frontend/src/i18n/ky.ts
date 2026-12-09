import { ky as commandant } from '../pages/commandant/strings'
import { ky as foreman } from '../pages/foreman/strings'
import { ky as instructor } from '../pages/instructor/strings'
import { ky as manager } from '../pages/manager/strings'
import { ky as worker } from '../pages/worker/strings'
import { ky as common } from './common'
import { ky as reasons } from './reasons'
import type { Dict } from './index'

export const ky: Dict = { ...common, ...reasons, ...commandant, ...manager, ...worker, ...instructor, ...foreman }
