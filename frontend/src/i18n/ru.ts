import { ru as commandant } from '../pages/commandant/strings'
import { ru as foreman } from '../pages/foreman/strings'
import { ru as instructor } from '../pages/instructor/strings'
import { ru as manager } from '../pages/manager/strings'
import { ru as worker } from '../pages/worker/strings'
import { ru as common } from './common'
import type { Dict } from './index'

export const ru: Dict = { ...common, ...commandant, ...manager, ...worker, ...instructor, ...foreman }
